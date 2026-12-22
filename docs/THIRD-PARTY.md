# 来源与许可证

- 产品参考：[Freefall v0.2.0](https://github.com/walidboulanouar/freefall/tree/e92774592e0f7502c630040acdf3fe2df6da1872)，固定提交 `e92774592e0f7502c630040acdf3fe2df6da1872`。上游 native 应用、权限自动化、Python/Rust 服务没有直接打入此兼容版；这里只保留可选本地／API 推理的思路与 OpenAI 兼容协议。上游原代码为 [MIT](https://github.com/walidboulanouar/freefall/blob/e92774592e0f7502c630040acdf3fe2df6da1872/LICENSE)。本项目不是 Freefall 官方版本。
- 推理引擎：[llama.cpp](https://github.com/ggml-org/llama.cpp/tree/15f00d21603db490f0a563b12e85080ae44a91d6)，固定提交 `15f00d21603db490f0a563b12e85080ae44a91d6`，MIT。打包时在 `licenses/llama.cpp.txt` 保留引擎许可证。
- 演示候选：千问官方 GGUF；随包分发时须保留对应许可证、固定来源与 SHA-256。DeepSeek 只指官方已蒸馏的候选权重；Google Gemma 须单独核实对应版本的下发条款；这里不预装也不代为接受条款。
- 只有已明确许可的训练数据和教师模型输出可进入后续微调或蒸馏。GGUF 的 Q4 是量化，不是专项蒸馏。
