# 来源与许可证

**2026-12-26 完整上游源码与许可锁：** [上游源码区](../upstreams/README.md) · [精确 source-lock.json](../upstreams/source-lock.json) · [新上游审计](UPSTREAM-REVIEW-20261226.md)。DSH 官方 alpha.2 `22f5e5ba5fe4990824a6d5101e75d752763d9ac0`（上游 MIT），Freefall HEAD `a85dec96ac00fbbd59b36a1f308a3b57c9a1c16a`（上游 MIT，同样保 v0.3.1 与旧提取锁）以独立 Gitlink 保留。上游各自许可证不变，完整源锁不代表重新授权或默认安装/运行。官方 AppImage 只保官方来源与校验；Freefall 原 Linux 库编译证据记录在 [专项](experiments/PREP-FREEFALL-LINUX-LOCKED-COMPILE-20261226.md)，发布实际第三方分发物前需继续逐依赖/模型/素材核许可。NOCA/XCap 保旧锁，Cua Driver 新增仅审计，不导入不兼容的第三方部分。

本仓库的原创代码、文档、角色设计、渲染器、动画和素材按根目录 [MIT LICENSE](../LICENSE) 授权。第三方代码、依赖、模型、品牌及其许可声明不因本项目采用 MIT 而被重新授权。保留已存在的 [BINARY-NOTICES.txt](BINARY-NOTICES.txt) 与第三方原始版权、许可证；后续引入上游代码时逐项记录版本、文件、差异与许可证。

- 新一轮组件评估：[Freefall 67d375713405aab12cea4bc5eadab121d822af71](https://github.com/walidboulanouar/freefall/tree/67d375713405aab12cea4bc5eadab121d822af71)，MIT。按 [融合记录](FREEFALL-FUSION.md) 提取通用机制与验证反例；涉及原始实现的改编保留 [Freefall 原 MIT 声明](licenses/Freefall-MIT.txt)。DSH 继续作为唯一主运行时，不引入 Freefall Brain、场景脚本或 UI。

- 新一轮研究参考：[NVIDIA/NOCA 0807956d52a0da2664259973ceb5d1e9122dd00f](https://github.com/NVIDIA/NOCA/tree/0807956d52a0da2664259973ceb5d1e9122dd00f)，NVIDIA 自有代码 Apache-2.0，依赖/第三方各自许可；[评估与拟复用清单](NOCA-REUSE-ASSESSMENT-20261224.md)目前只读，不含 NVIDIA 源代码、权重、运行依赖或部署。未来实际复制/改编逐文件固定来源、保留版权、LICENSE/NOTICE 和修改记录，审计第三方，不重新授权为 MIT。

- 产品参考：[Freefall v0.2.0](https://github.com/walidboulanouar/freefall/tree/e92774592e0f7502c630040acdf3fe2df6da1872)，固定提交 `e92774592e0f7502c630040acdf3fe2df6da1872`。上游 native 应用、权限自动化、Python/Rust 服务没有直接打入此兼容版；这里只保留可选本地／API 推理的思路与 OpenAI 兼容协议。上游原代码为 [MIT](https://github.com/walidboulanouar/freefall/blob/e92774592e0f7502c630040acdf3fe2df6da1872/LICENSE)。本项目不是 Freefall 官方版本。
- 推理引擎：[llama.cpp](https://github.com/ggml-org/llama.cpp/tree/15f00d21603db490f0a563b12e85080ae44a91d6)，固定提交 `15f00d21603db490f0a563b12e85080ae44a91d6`，MIT。打包时在 `licenses/llama.cpp.txt` 保留引擎许可证。
- 演示候选：千问官方 GGUF；随包分发时须保留对应许可证、固定来源与 SHA-256。DeepSeek 只指官方已蒸馏的候选权重；Google Gemma 须单独核实对应版本的下发条款；这里不预装也不代为接受条款。
- 只有已明确许可的训练数据和教师模型输出可进入后续微调或蒸馏。GGUF 的 Q4 是量化，不是专项蒸馏。
