import Foundation
import AVFoundation

struct VideoMeta: Codable {
    let filename: String
    let path: String
    let wavPath: String
    let creationDateISO: String
    let creationEpoch: Double
    let locationISO6709: String
    let lat: Double?
    let lon: Double?
    let durationSec: Double
    let clipStartSec: Double
    let clipLenSec: Double
}

func parseISO6709(_ s: String) -> (Double, Double)? {
    // e.g. +35.6762+139.6503+040.000/
    let clean = s.trimmingCharacters(in: CharacterSet(charactersIn: "/ "))
    let pattern = #"([+-]\d+(?:\.\d+)?)([+-]\d+(?:\.\d+)?)"#
    guard let re = try? NSRegularExpression(pattern: pattern),
          let m = re.firstMatch(in: clean, range: NSRange(clean.startIndex..., in: clean)),
          let r1 = Range(m.range(at: 1), in: clean),
          let r2 = Range(m.range(at: 2), in: clean),
          let lat = Double(clean[r1]),
          let lon = Double(clean[r2]) else { return nil }
    return (lat, lon)
}

func writeWAV(samples: [Int16], sampleRate: UInt32, to url: URL) throws {
    var data = Data()
    let dataSize = UInt32(samples.count * 2)
    let riffSize = UInt32(36 + dataSize)
    let byteRate = sampleRate * 2
    let blockAlign: UInt16 = 2
    let bitsPerSample: UInt16 = 16
    let audioFormat: UInt16 = 1
    let channels: UInt16 = 1
    let fmtChunkSize: UInt32 = 16

    func appendLE<T: FixedWidthInteger>(_ v: T) {
        var le = v.littleEndian
        withUnsafeBytes(of: &le) { data.append(contentsOf: $0) }
    }

    data.append("RIFF".data(using: .ascii)!)
    appendLE(riffSize)
    data.append("WAVE".data(using: .ascii)!)
    data.append("fmt ".data(using: .ascii)!)
    appendLE(fmtChunkSize)
    appendLE(audioFormat)
    appendLE(channels)
    appendLE(sampleRate)
    appendLE(byteRate)
    appendLE(blockAlign)
    appendLE(bitsPerSample)
    data.append("data".data(using: .ascii)!)
    appendLE(dataSize)
    samples.withUnsafeBytes { data.append(contentsOf: $0) }
    try data.write(to: url)
}

func extractWAV(asset: AVURLAsset, startSec: Double, lengthSec: Double, outURL: URL) async throws -> Bool {
    let tracks = try await asset.loadTracks(withMediaType: .audio)
    guard let audioTrack = tracks.first else { return false }

    let reader = try AVAssetReader(asset: asset)
    let start = CMTime(seconds: startSec, preferredTimescale: 600)
    let dur = CMTime(seconds: lengthSec, preferredTimescale: 600)
    reader.timeRange = CMTimeRange(start: start, duration: dur)

    let outputSettings: [String: Any] = [
        AVFormatIDKey: kAudioFormatLinearPCM,
        AVSampleRateKey: 16000.0,
        AVNumberOfChannelsKey: 1,
        AVLinearPCMBitDepthKey: 16,
        AVLinearPCMIsFloatKey: false,
        AVLinearPCMIsBigEndianKey: false,
        AVLinearPCMIsNonInterleaved: false
    ]

    let output = AVAssetReaderTrackOutput(track: audioTrack, outputSettings: outputSettings)
    guard reader.canAdd(output) else { return false }
    reader.add(output)
    reader.startReading()

    var samples: [Int16] = []
    let maxSamples = Int(lengthSec * 16000.0)
    samples.reserveCapacity(maxSamples + 4096)

    while let sampleBuffer = output.copyNextSampleBuffer() {
        guard let blockBuffer = CMSampleBufferGetDataBuffer(sampleBuffer) else { continue }
        var lengthAtOffset: Int = 0
        var totalLength: Int = 0
        var dataPointer: UnsafeMutablePointer<Int8>?
        let status = CMBlockBufferGetDataPointer(
            blockBuffer,
            atOffset: 0,
            lengthAtOffsetOut: &lengthAtOffset,
            totalLengthOut: &totalLength,
            dataPointerOut: &dataPointer
        )
        guard status == kCMBlockBufferNoErr, let ptr = dataPointer else { continue }

        let count = totalLength / MemoryLayout<Int16>.size
        ptr.withMemoryRebound(to: Int16.self, capacity: count) { int16Ptr in
            let take = min(count, maxSamples - samples.count)
            if take > 0 {
                samples.append(contentsOf: UnsafeBufferPointer(start: int16Ptr, count: take))
            }
        }
        if samples.count >= maxSamples { break }
    }
    reader.cancelReading()
    if samples.count < 16000 { return false }

    try writeWAV(samples: samples, sampleRate: 16000, to: outURL)
    return true
}

let args = CommandLine.arguments
let inputDir = args.count > 1 ? args[1] : "."
let wavDir = args.count > 2 ? args[2] : "/tmp/concert_wavs"
let metaOut = args.count > 3 ? args[3] : "/tmp/concert_meta.json"
let maxClipSec = args.count > 4 ? (Double(args[4]) ?? 55.0) : 55.0

let fm = FileManager.default
try? fm.createDirectory(atPath: wavDir, withIntermediateDirectories: true)

// Support scanning a directory OR reading an explicit file list (@/path/to/list.txt)
var videoURLs: [URL] = []
if inputDir.hasPrefix("@") {
    let listPath = String(inputDir.dropFirst())
    if let content = try? String(contentsOfFile: listPath, encoding: .utf8) {
        for line in content.components(separatedBy: .newlines) {
            let trimmed = line.trimmingCharacters(in: .whitespacesAndNewlines)
            if !trimmed.isEmpty {
                videoURLs.append(URL(fileURLWithPath: trimmed))
            }
        }
    }
} else if let enumerator = fm.enumerator(
    at: URL(fileURLWithPath: inputDir),
    includingPropertiesForKeys: [.isRegularFileKey],
    options: [.skipsHiddenFiles]
) {
    for case let url as URL in enumerator {
        let ext = url.pathExtension.lowercased()
        if ["mov", "mp4", "m4v"].contains(ext) {
            videoURLs.append(url)
        }
    }
}
videoURLs.sort { $0.path < $1.path }

let sem = DispatchSemaphore(value: 0)
let _ = Task {
    var results: [VideoMeta] = []
    let iso = ISO8601DateFormatter()
    iso.formatOptions = [.withInternetDateTime, .withTimeZone]
    iso.timeZone = TimeZone.current

    let qtFmt = DateFormatter()
    qtFmt.dateFormat = "yyyy-MM-dd'T'HH:mm:ssZ"

    for (idx, url) in videoURLs.enumerated() {
        let asset = AVURLAsset(url: url)
        let dur = (try? await asset.load(.duration)).map { CMTimeGetSeconds($0) } ?? 0
        let commonMeta = (try? await asset.load(.commonMetadata)) ?? []
        let allMeta = (try? await asset.load(.metadata)) ?? []

        var creationStr = ""
        var loc = ""

        for item in (allMeta + commonMeta) {
            let id = item.identifier?.rawValue ?? ""
            if id == "mdta/com.apple.quicktime.creationdate", let s = try? await item.load(.stringValue), !s.isEmpty {
                creationStr = s
            }
            if id == "mdta/com.apple.quicktime.location.ISO6709", let s = try? await item.load(.stringValue), !s.isEmpty {
                loc = s
            }
        }
        var dateObj: Date? = nil
        if !creationStr.isEmpty {
            dateObj = qtFmt.date(from: creationStr) ?? iso.date(from: creationStr)
        }
        if dateObj == nil {
            if let creation = try? await asset.load(.creationDate), let d = try? await creation.load(.dateValue) {
                dateObj = d
                creationStr = iso.string(from: d)
            } else if let vals = try? url.resourceValues(forKeys: [.creationDateKey, .contentModificationDateKey]),
                      let d = vals.creationDate ?? vals.contentModificationDate {
                dateObj = d
                creationStr = iso.string(from: d)
            }
        }

        // Skip initial intro/applause and extract core vocal clip
        let startSec = dur > maxClipSec + 10 ? min(dur * 0.22, dur - maxClipSec) : (dur > 15 ? dur * 0.10 : 0)
        let clipLen = min(maxClipSec, max(1.0, dur - startSec))

        let wavURL = URL(fileURLWithPath: "\(wavDir)/clip_\(String(format: "%04d", idx)).wav")
        let ok = (try? await extractWAV(asset: asset, startSec: startSec, lengthSec: clipLen, outURL: wavURL)) ?? false

        let coords = parseISO6709(loc)
        results.append(VideoMeta(
            filename: url.lastPathComponent,
            path: url.path,
            wavPath: ok ? wavURL.path : "",
            creationDateISO: creationStr,
            creationEpoch: dateObj?.timeIntervalSince1970 ?? 0,
            locationISO6709: loc,
            lat: coords?.0,
            lon: coords?.1,
            durationSec: (dur * 10).rounded() / 10,
            clipStartSec: (startSec * 10).rounded() / 10,
            clipLenSec: (clipLen * 10).rounded() / 10
        ))
    }

    results.sort { $0.creationEpoch < $1.creationEpoch }

    let enc = JSONEncoder()
    enc.outputFormatting = [.prettyPrinted]
    let data = try enc.encode(results)
    try data.write(to: URL(fileURLWithPath: metaOut))
    print("EXTRACTED total=\(results.count)")
    sem.signal()
}
sem.wait()
