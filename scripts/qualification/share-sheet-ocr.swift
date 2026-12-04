import Foundation
import Vision

struct RecognizedLabel: Encodable {
    let text: String
    let x: Double
    let y: Double
}

let screenshot = URL(fileURLWithPath: CommandLine.arguments[1])
let request = VNRecognizeTextRequest()
request.recognitionLanguages = ["en-US"]
request.recognitionLevel = .accurate
try VNImageRequestHandler(url: screenshot).perform([request])

let labels = (request.results ?? []).compactMap { observation -> RecognizedLabel? in
    guard let candidate = observation.topCandidates(1).first else { return nil }
    return RecognizedLabel(
        text: candidate.string,
        x: Double(observation.boundingBox.midX),
        y: 1 - Double(observation.boundingBox.midY)
    )
}
let encoder = JSONEncoder()
encoder.outputFormatting = [.prettyPrinted, .sortedKeys]
FileHandle.standardOutput.write(try encoder.encode(labels))
