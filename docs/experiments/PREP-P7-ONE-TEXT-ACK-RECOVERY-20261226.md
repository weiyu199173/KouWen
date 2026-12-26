# P7 单次文字界面回执防重复：独立恢复起点（2026-12-26）

原可信父 `8e91511d3f64ebe3c1a5efa610d3484c7516eba2` / tree `9a473be5973f0e35ec3d6e339d8a70e9362a4e83`。此处只保全真实上一轮已测试的测试 blob `31a5eadd90373ba05feea02372acb8e9efa32ccf`，不是已修复候选。

上一轮云端真实原 pet.js + bridge.js 的受控本机 HTTP 反例：及时 HTTP200 受理后、以及回执未知后（原仍为旧 available=true），各手动第二次 submit，实际各收到 2 个本机 POST 而非应有 1，2/2 红，0.273s。首次反例还实际证实 disabled=false（两红）。此只证明多余本机请求，不代表第二个真实模型调用；原 P7 Host 单次 admission 仍有效。

同轮曾修好且验新 Node 173/173、Python 12发现11过1原缺官资源 skip，本机临时 commit 2280c145b93eb90fda447b4fce805c65d74d33f2 / tree 5b05d23867e35bb6e8f8982dfb95a2ab330c4421；上传中真实云断线、重连后原目录已消失，仅本测试 blob 从 GitHub 按 SHA 取回，原其余四 blob 404、无完整远端树或 ref。不得称旧生产源码或整树已恢复。

本次获准在此独立恢复分支，以可信原父生产源码重新最小实现同一体验，再实际测试新候选；非恢复或复用旧源码。复现旧红只读原父 web：

```sh
XUKONG_REVIEW_WEB=<exact-8e91511>/desktop/pet/web node --test \
 --test-name-pattern='paired one-text acceptance immediately|paired one-text unknown' \
 desktop/pet/tests/test_review_text_feedback.cjs
```

范围：原明确 P7 一次本机文字提交的 UI 防重复，未知保原文、如实待核对，及时确定拒绝保原明确入口；同一页旧 poll/断线不恢复权限，新真正独立 native 页不继承。原官任务、运行时、模型、Host、权限/Stop、其他路线、用户设备与 main 不动。恢复测试全部虚构。若云再断，本轮停止，不重写或重复连接。
