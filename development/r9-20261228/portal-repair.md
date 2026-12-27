# Linux Portal Start response correction

- Reported real symptom: monitor selection and system sharing indicator appeared, but the native client waited for the Portal Start response until its 60-second timeout. Computer control was not yet initialized.
- Correctness gap: prior client subscribed to a predicted request path and discarded the actual returned path. The corrected implementation subscribes before the method call, retains the actual returned request handle, filters buffered responses by the authentic Portal owner and exact returned path, and uses that handle for timeout cleanup. This preserves the system's actual capture and input consent, device receipt and native Stop behavior.
- Fixed stage diagnostics expose only the method, whether the returned handle matched the predicted handle, and response outcome. No screen frames, raw D-Bus payload, tokens or user information are logged by this diagnostic.
- The exact source delta is `portal-returned-handle.patch` (SHA-256 `a1f51f001272f357a6c20d5c462828c8e39e290a67cf90ae0ed3ae0dfa41f9f3`), applied against the original R9 Freefall native tree. Changed source files: `clients/linux/src/portal_dbus.rs`, `clients/linux/Cargo.toml`, `clients/Cargo.lock`.
- Final native build: Ubuntu 24.04, Rust 1.98.1, Gio and PipeWire enabled, locked dependencies, GLIBC 2.39; ELF SHA-256 `d4d1fdcb33afbb9b43e7140b8a7b95d5035c763dd5c0d34d8507458af33114dc`.
- 129 full-feature software tests passed; one private D-Bus fixture was not run because the test environment denied its socket. Local dynamic dependency check, owner-pipe EOF without opening devices, exact installation digest and candidate entry-point check passed. Real desktop interaction remains to be verified. The actual mismatch on a specific GNOME request is not assumed until observed.

Reference: [XDG Desktop Portal Request specification](https://flatpak.github.io/xdg-desktop-portal/docs/doc-org.freedesktop.portal.Request.html).

This checkpoint preserves the correction; it is not a claim of a complete public R9 build.
