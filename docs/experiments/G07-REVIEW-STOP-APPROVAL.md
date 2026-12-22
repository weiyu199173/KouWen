# G07: waiting for Stop must not enable approval again in the same view

Pinned parent: `5098c1dcd797168ecbe4d27cdfd3586b2a1062a6`.

When the user clicks the existing task Stop while review A is visible, the same page no longer offers or dispatches approval for A during this page lifetime. It continues to show only the existing pending/unknown/confirmed notices: this guard is not a Stop receipt. The separate Stop remains available as allowed by the real task state; the review's explicit withdrawal button is not disabled by this guard. A genuinely new review B retains its normal approval controls. No automatic resend. This is in-memory display/input protection, not a server ordering promise, persistence across refresh, a guard across tabs, or recall of a request made before the user clicked Stop.

The speech path is unchanged. The final invited utterance `不是这条` produces an independently editable dictation while A awaits review. Neither the draft nor its read-only category approves, stops, or revokes the native task. The user still explicitly uses the local Stop.

Tested with actual Host, local Handler path, stock pet/bridge and an in-memory visual/receipt fixture, using fabricated audio, recognition, tasks and transport. In the controls, the original view still offered the old button while a Stop receipt was held and while a network error prevented confirmation. The test intercepts any unexpected approve event before it reaches the Host and never starts a tool. The new guard blocks those events, keeps manual Stop available, preserves the draft, and leaves new B eligible. Only an actual Host result can show `已取消，未开始`. No real browser, device, external task, account, profile or application is used.
