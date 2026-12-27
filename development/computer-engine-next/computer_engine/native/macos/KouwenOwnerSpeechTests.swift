import Foundation
import Testing
@testable import FreefallClient
import FreefallCore

@MainActor @Suite struct KouwenOwnerSpeechTests {
    func make(owner: Bool = true) -> ClientSession {
        var cfg = SessionConfig()
        cfg.mode = .dryRun; cfg.captureEnabled = false; cfg.inputTap = false
        if owner { cfg.ownerToken = "fixture-only-owner" }
        let s = ClientSession(config: cfg)
        if owner { s.expectedBrainProof = "fixture-proof" }
        return s
    }
    func connect(_ s: ClientSession, proof: String? = "fixture-proof") {
        var d: [String: JSONValue] = ["session": "s_fixture", "brain": "freefall/0.3", "provider": "fake:demo"]
        if let proof { d["owner_proof"] = .string(proof) }
        s.handle(Envelope(type: EventType.sessionCreated, ts: 0, data: .object(d)))
    }
    @Test func speechUsesOnlyTheAuthenticatedNativeSession() {
        let s = make(); defer { s.close() }
        var sent: [Envelope] = []
        s.connection.sentTap = { sent.append($0) }
        #expect(!s.sendKouwenSpeech(.start(id: "early")))
        connect(s)
        #expect(s.sendKouwenSpeech(.start(id: "u")))
        #expect(s.sendKouwenSpeech(.transcript(id: "u", revision: 1, text: "打开", final: false, correctionOf: "old")))
        #expect(s.sendKouwenSpeech(.end(id: "u")))
        #expect(s.sendKouwenSpeech(.transcript(id: "u", revision: 2, text: "打开浏览器", final: true, correctionOf: "old")))
        #expect(s.sendKouwenSpeech(.cancel(id: "old", scope: .task)))
        #expect(sent.count == 5 && sent.allSatisfy { $0.session == "s_fixture" })
        #expect(sent.map(\.type) == ["kouwen.speech.start", "kouwen.speech.transcript", "kouwen.speech.end", "kouwen.speech.transcript", "kouwen.speech.cancel"])
        #expect(sent[1].data["correction_of"] == nil)
        #expect(sent[3].data["correction_of"] == .string("old"))
        #expect(!s.sendKouwenSpeech(.transcript(id: "u", revision: UInt64.max, text: "x", final: true, correctionOf: nil)))
        #expect(!s.sendKouwenSpeech(.start(id: "")))
        s.userStop()
        #expect(sent.last?.type == EventType.inputNack)
        #expect(!s.sendKouwenSpeech(.start(id: "late")))
    }
    @Test func wrongOwnerAndAlreadyCapturingNeverSendTypedSpeech() {
        let wrong = make(); defer { wrong.close() }
        connect(wrong, proof: "wrong")
        #expect(!wrong.sendKouwenSpeech(.start(id: "u")))
        let external = make(owner: false); defer { external.close() }
        connect(external, proof: nil)
        #expect(!external.sendKouwenSpeech(.start(id: "u")))
        let own = make(); defer { own.close() }; connect(own)
        own.microphoneOpen = { true }
        #expect(!own.sendKouwenSpeech(.start(id: "u")))
    }
}
