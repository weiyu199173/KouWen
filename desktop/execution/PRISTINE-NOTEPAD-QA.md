# Private pristine TextPattern qualification

Not a launcher for regular users. No change to the product, `qt_source` CLI,
existing native guards or launchers. Do not run against a personal machine or
a desktop with any existing Notepad instance.

1. In an authorized disposable native x64 Win10 Home/Pro client test desktop,
   use an ordinary, non-elevated local console account. Run the existing
   platform/dependency preflight. This does not qualify editor behavior.
2. In the separately trusted QA host, create and bind its own fixed Qt
   fixture window using the existing native/DOM verifier. Prepare its
   trusted UIA modules. The user who can see this exact host explicitly
   approves one hidden test launch (tell them it may remain hidden).
   The same worker that owns this approved fresh source gate creates
   `PristineNotepadProbe` with that gate and its already bound
   `fresh_source` callback. Do not accept a URL, path, external session,
   user process handle, or JSON preflight report as authority.
3. Operator asks to launch once; call `begin(confirmed=True)` on the owner.
   The target is the fixed system classic executable, with no arguments.
   Existing Notepad means no launch. After the test child has initialized,
   operator asks to check once within the bounded ready window; call
   `observe_once(requested=True)` on the same owner. No retries after failure.
   The fixture remains foreground and its document generation does not change.
4. Capture only fixed status, phase limit and OS/Qt version. Expect
   `pristine-empty-observed` only if exact raw empty via that owned hidden
   Edit's TextPattern. Unsupported, synthesized newline, uncertain identity,
   changed source/focus, or timeout all mean `pristine-empty-unconfirmed`,
   not verified. The probe never consumes a post-write proof or grants SUBMIT.
5. No reveal or process cleanup is performed. If the launch might have
   happened, the in-process slot stays held until a separate read-only
   `reconcile_owned_exit()` proves the original bound process exited.
   If needed the authorized operator ends their disposable QA session
   independently. Do not close/reveal any editor as probe cleanup.

The test module uses only Linux synthetic objects. A positive reading on a real
installation would qualify availability of this **one prewrite observation**,
not editor writing, Win10 compatibility or release readiness.
