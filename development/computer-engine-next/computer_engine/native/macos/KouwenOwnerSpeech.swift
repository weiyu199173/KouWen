import Foundation
import FreefallCore

public enum KouwenCancelScope: String { case speech, playback, task }
public enum KouwenSpeechEvent {
    case start(id: String)
    case end(id: String)
    case transcript(id: String, revision: UInt64, text: String, final: Bool, correctionOf: String?)
    case cancel(id: String?, scope: KouwenCancelScope)
    func wire() -> (String, [String: JSONValue]) {
        switch self {
        case .start(let id): return ("kouwen.speech.start", ["id": .string(id)])
        case .end(let id): return ("kouwen.speech.end", ["id": .string(id)])
        case .transcript(let id, let revision, let text, let final, let correction):
            var data: [String: JSONValue] = ["id": .string(id), "revision": .number(Double(revision)), "text": .string(text), "final": .bool(final)]
            if final, let correction { data["correction_of"] = .string(correction) }
            return ("kouwen.speech.transcript", data)
        case .cancel(let id, let scope): return ("kouwen.speech.cancel", ["id": id.map { .string($0) } ?? .null, "scope": .string(scope.rawValue)])
        }
    }
}
