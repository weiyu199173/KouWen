public extension ClientSession {
    /// Locally accepted event, not execution/result receipt. The existing
    /// authenticated owner transport and native brain decide the task.
    @MainActor @discardableResult
    func sendKouwenSpeech(_ e: KouwenSpeechEvent) -> Bool {
        guard config.ownerToken != nil, expectedBrainProof != nil, brainVerified,
              sessionID != nil, !closed, !stopped, mayTalk, live == nil,
              !(microphoneOpen?() ?? false) else { return false }
        let (kind, data) = e.wire()
        // Match the existing Python owner receiver's integer and identifier bounds.
        if case .number(let n)? = data["revision"], n >= 1e15 { return false }
        if case .string(let id)? = data["id"], id.isEmpty || id.unicodeScalars.count > 128 { return false }
        send(kind, data)
        return true
    }
}
