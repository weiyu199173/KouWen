# macOS owner integration candidate
Uses the original Freefall AppState and the same authenticated ClientSession.
Native push-to-talk and Live feed the original microphone. The explicit external
speech ingress is only accepted by that verified app-owned session when native
mic/Live are not active. No alternate WebSocket or capture path.
Exact isolated source staging and workflow static checks succeeded. Swift/macOS
build and fixture execution are not yet verified; they are part of the GitHub
macOS candidate job. KouWen's outer native App still needs to invoke the interface.
