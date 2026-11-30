// Independent machine-readable extraction of downloaded official table images.
// macOS: swift scripts/ocr_source.swift data/sources/2025_C06-32.jpg
import Foundation
import Vision
import AppKit
for path in CommandLine.arguments.dropFirst() {
    let url = URL(fileURLWithPath: path)
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["zh-Hans", "en-US"]
    request.usesLanguageCorrection = false
    let handler = VNImageRequestHandler(url: url, options: [:])
    try handler.perform([request])
    let values = (request.results ?? []).compactMap { item -> [String: Any]? in
        guard let text = item.topCandidates(1).first else { return nil }
        return ["text":text.string,"confidence":text.confidence,"x":item.boundingBox.midX,"y":item.boundingBox.midY]
    }
    let data = try JSONSerialization.data(withJSONObject: ["file":path,"blocks":values], options: [.sortedKeys])
    print(String(data:data,encoding:.utf8)!)
}
