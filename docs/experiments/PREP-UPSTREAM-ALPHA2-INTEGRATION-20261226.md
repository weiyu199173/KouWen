# 完整上游与 alpha.2 迁移预合（2026-12-26）

承接 [a58eee2](https://github.com/weiyu199173/KouWen/tree/a58eee211af6f73db6e8cddabda42166d06fedab)。准确合取 [1bda6e9](https://github.com/weiyu199173/KouWen/tree/1bda6e97dc60c48ba497ca08615d9d9db148369c) 相对共同父 8e91511d 的 12 个源/测试/文档路径，逐一验证在 a58 父的旧 blob（或原本无文件）与共同基线相同。保留两个 160000 gitlinks 和 C 终态退帧修复；原 CORE、TASKS、PROJECT-STATUS、默认 WebP 及正式权限不变。

**独立核对实际产物与软件：**

- A 单次取得的原官方 AppImage 411627755 bytes，独立读取其全部 SHA512 与官方 alpha.2 feed 一致；未重下载、更改执行位或运行 AppImage。对已静态提取的 248470492-byte ASAR，原 manifest/文件 integrity 验证实际 build fcc13654bc7cc293358c690b2f45f8d74c023849，dirty false；三核心 ASR 模块哈希及原 P7 provider pin 一致。独立用新 helper 校验完整 ASAR SHA256 后重取 16 个公开官 JS/manifest 包的 301 个文件，逐文件哈希全部与 A 的原提取相同。这里不是完整应用启动。
- 首段 7 个离线 launcher 用例 6 通过，1 原 Three 资源 skip。两版真实官 Settings/Loader/Client ConfigForms 联合原 Host 虚构 SQLite fixture 各通过；原 appearance preview.3 字节精确不变，显式 preview.4 源不变（仅候选 manifest/README）。
- 终段真实官 Loader/SpeechToText 及自有数字 127 合成 ASR 单 POST 1/1，普通 provider 不动/缺行拒；真实官 Cordis 与 registry 的 in-process wire 替身通过，单次发信、第二次和 Stop 拒、原方法及 fetch 恢复。原 Capture/Host 合成语音/撤回/unknown Stop/显式再次请求 4/4（3.622 秒）。没有重跑已知云 AF_UNIX 缺资源的 2 例，未称真实官 App/session 接通或真人改口完成。
- 新旧 packer 实际重建：alpha.1 P7 原 19779 bytes，SHA256 b93630a94129ee617591aaf081201a339a6cdf598c404c0a31ad56de0377e7e6，逐字节等 8e 原 packer；显式 alpha.2 候选 19981 bytes、SHA256 75d4253e02444e0840cd31e36c13ba7a298444aaa5d4284480955fe70d395ee2，只改 manifest version/engine 及 README，原 P7 runtime 所有字节、ASR pin 不动。两版实际安装均不是此次操作。

原详细报告见 [A 原专项](PREP-OFFICIAL-DESKTOP-ALPHA2-MIGRATION-20261226.md) 、[前置整合](PREP-UPSTREAM-SOURCE-AND-TERMINAL-FRAME-INTEGRATION-20261226.md) 与 [源码锁](../../upstreams/README.md)。此次 alpha.2 native paired-launch 仍关闭，仅显式离线核验；尚无真实原官 GUI/同 session/Unix/实际模型/设备证据，原 alpha.1 回退保持。完整上游按需启用，未默认初始化、运行或安装；Freefall 实际捕获库接缝另待精确整合。不修改用户机、读取私人档案、调用真实 API、发布 Pages 或合 main。
