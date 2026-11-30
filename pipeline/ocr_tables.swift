import Foundation
import Vision
for path in CommandLine.arguments.dropFirst() {
    let request=VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.recognitionLanguages = ["en-US"]
    request.usesLanguageCorrection = false
    try VNImageRequestHandler(url:URL(fileURLWithPath:path),options:[:]).perform([request])
    let blocks=(request.results ?? []).compactMap { r -> [String:Any]? in
        guard let t=r.topCandidates(1).first else {return nil}
        return ["text":t.string,"confidence":t.confidence,"x":r.boundingBox.midX,"y":r.boundingBox.midY]
    }
    let data=try JSONSerialization.data(withJSONObject:["file":path,"blocks":blocks],options:[.sortedKeys])
    print(String(data:data,encoding:.utf8)!)
}
