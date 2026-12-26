# Official 0.4.0-rc.1 migration candidate (2026-12-27)

The official alpha.2 rollback remains an exact version, not an engines range.
This is a source/package and controlled software checkpoint, **not** an assertion
that a desktop operation, ordinary voice, or all installed-plugin paths passed.

## Official release and artifact identity

- [Official source commit](https://github.com/deepseek-ai/deepseek-harness/commit/a27af8b2726eccfcbdbffc1c79b5100248bb81bc), actual compare +53/-0 from `22f5e5ba5fe4990824a6d5101e75d752763d9ac0` (alpha.2).
- [Official Linux develop](https://download.deepseek.com/dsh-desk/feeds/linux-x64/develop-linux.yml) and [nightly](https://download.deepseek.com/dsh-desk/feeds/linux-x64/nightly-linux.yml) metadata both returned 200 and the same version/digest. Release time 2026-12-26T16:04:19.373Z, staging 100. The generic `latest-linux.yml` was 404. Public npm version endpoints for `@deepseek-ai/dsh` and `@deepseek-ai/dsh-sdk-client` returned RC1; GitHub Releases tag query was unavailable. These are not substitutes for the complete AppImage.
- [Verified official develop AppImage](https://download.deepseek.com/dsh-desk/bin/linux-x64/develop/deepseek-harness-0.4.0-rc.1-linux-x86_64.AppImage): exactly 411660475 bytes, SHA512 `ypuA8Jv0cngh31P96YHxy/ARdXIl+MS22jLUvWq8AzhqVrstcA9uMKjWd7LZvfWiaj4wxIeEizdBtqde8mylmQ==`. Full artifact independently verified on Linux. Static app.asar 248609953 bytes SHA256 `61185752fe684b098c4e5d0f15f4267804b9b0abb5d7445649d45646b43a2187`; desktopBuild `ffc697bec91f2534da31a64de8202ae0f2deae60`, clean. The source tag and packaged build hash are different evidence. The actual bundled CLI is `dsh/node_modules/@deepseek-ai/dsh-desktop-host/lib/cli.js` under the verified RC1 desktop runtime, checked `--version` 0.4.0-rc.1, Node 24.22.3. Do **not** install through a previous alpha.2 CLI wrapper.
- Actual public ASAR binary entry hash comparison found unchanged LLM, Agent, Session/Controller, AgentLoop, Gateway-dependent memory closure (eleven modules with version pins), commands/tools, web, schedule, credentials/auth, ASR and TTS registry. Exact original public ASR and Desktop authentication apply-function hashes also matched. These observations do not by themselves prove the complete process or installed UI.
- Real RC1 Cordis 4.3.0 and Cosmokit 1.11.0 have the same entry bytes as the old locked prereleases; Schemastery **3.21.0** is a new peer (actual `lib/index.cjs` SHA256 `aca1c1a47c7b6034feee01501aefca3e6dd97a0bac4fe334fd30647ae5a9e480`). In particular, do not install the earlier candidate retaining the alpha.2 schema peer. The public alpha.3 upgrade guide moves TypeScript LLM augmentation to `/types` without runtime export changes; the official transcript width change concerns transcript node CSS, not the independent ball. Actual client module/config boot code changed, so the real settings slot still needs a runtime check. Some additional public npm archive requests timed out; do not infer those byte-identical. This audit does not establish that Linux official CUA has become a new supported capability.

## Four exact separate candidate packages

Use `python3 -B packages/<name>/pack_local.py <new-output> --official-rc1-candidate`.
All four retain the original alpha.2 manifest and default output byte-for-byte. RC1
artifacts have separate versions and exact engines, and new schema peers where
applicable. Every other archived member was byte-identical. Neither installing
nor overwriting a provider, profile, credential, model, permission or database
is part of this operation.

| package | RC1 version suffix | bytes | SHA256 |
|---|---|---:|---|
| appearance-settings | preview.6-rc1.1 | 8133 | `cd6f796d610ff08cb43d3a852c2d905fd15f42e6bc8cb58e901bb273b8dd460d` |
| memory-commands | preview.6-rc1.1 | 22100 | `ad1ed48d29ae4cf1afe2f34581f3325924591f29f3f7895f6634630dd9d8f745` |
| personality | preview.3-rc1.1 | 7184 | `727b9c60c1fbd67842550e50343fa3474b7122423d2b5d5fbac3c5db0dbb0440` |
| dot-schedule | preview.3-rc1.1 | 14259 | `e407fb81aface6e4b69b666a5be459e592869c76f461322627c0606ba09792a4` |

Local isolated original package regressions 19/19 passed (first two memory
fixture runs lacked the original desktop Python source, not silently ignored;
copying the exact original source repaired test setup). Separately verified four
old rollback archives exactly equal and RC1 member contents. No real API/audio/
input device or personal profile used. Ordinary is a separately integrated
package: do not silently substitute or relax the dormant alpha.1 companion.

## Small real official component validation

`python3 -B -m desktop.qa.prepare_official_alpha2_memory_modules <verified-absolute-RC1-app.asar> <new-private-directory> --official-rc1-candidate`

Then `node packages/dsh-memory-commands/test/official-normal-command-shipped-fixture.mjs <new-private-directory>/node_modules <new-private-directory>/pins.json`.
Entire ASAR, official manifest, every extracted member and eleven main entry
identities are pinned; the fixture makes seven actual SQLite operations with
fictional notes in a new private directory, no model/real app or external services.
Other official component fixture entry points remain in the existing packages:
`official-alpha2-clarification-settings.mjs <unpacked-RC1-candidate> <public-verified-graph> --official-rc1-candidate` and `official-schedule-service-fixture.mjs <repo> <public-verified-test-graph> --official-rc1-candidate`.
The former validates the new schema/core hashes and packaged peer; the latter
still needs the actual AgentLoop testkit. Do not claim these runtime tests passed
merely because syntax checks or entry fingerprints matched. No change to CORE,
TASKS, actual provider configuration or core desktop permissions is warranted.
