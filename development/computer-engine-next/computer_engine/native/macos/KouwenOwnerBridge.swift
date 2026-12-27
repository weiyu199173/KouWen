import Foundation
import FreefallClient
import FreefallCore

/// In-process actions: the existing AppState owns its native session.
enum KouwenOwnerAction {
    case text(String)
    case talkPressed, talkReleased
    case live(Bool)
    case speech(KouwenSpeechEvent)
    case stop
}
extension AppState {
    @MainActor @discardableResult
    func receiveKouwenOwner(_ action: KouwenOwnerAction) -> Bool {
        switch action {
        case .text(let text):
            guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return false }
            ask(text)
            return true
        case .talkPressed:
            startListening()
            return listening
        case .talkReleased:
            let was = listening
            stopListening()
            return was
        case .live(let on):
            setLive(on)
            return live == on
        case .speech(let event):
            guard !listening, !live, status == .connected, disclosureAccepted,
                  let session else { return false }
            if case .start = event, checkReadiness(for: .typed) != nil { return false }
            return session.sendKouwenSpeech(event)
        case .stop:
            stop()
            return true
        }
    }
}
