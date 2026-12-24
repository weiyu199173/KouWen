# 独立 B 线：自然语音多根委托、单批额度、旧回执拒绝与原简报

2026-12-24。只对显式 **本机假 TLS 夹具** 的多根接缝验收。真实自然语音预览此前已准备的 3ffa6594 仍不变，本次不扩大真实服务/设备权限、不发布、不改变 CORE/TASKS 验收。

## 精确来源与方法
- 独立实际受测 `a6772b2643b57f77c7e3feac1a46ac5183c98104` / tree `80b9cf67c5e5c7e56cfe027b1af26e6a782b36cf`。A 最终审查树 `f1f3701995ed21cb4642a8fcce99822c41545c21` / tree `5c20d2972b9e22eb559ba5c832fb068ed8a0388a`；独立从 GitHub 逐项核对 8 个受改动的程序/原 UI 测试 blob 与实跑树一致。仅后续档案/专项测试新增。
- 云电脑重启，之前公开 ASR/KWS 模型及 TTS 公开 PCM 临时缓存没有保留；**本轮明确使用合成可信 SequenceScope/OrderedSpeechMark 和本地融合 wake 决策的测试事件，不是真实 KWS、ASR 或录音**。基线原 wire 真实自有 TLS 17/17、原分离宠界面测试 35/35 重新通过。共享已恢复 npm 锁依赖（667 包）只读复用，原官方 DSH SDK 实际启动、真实官方 Search 插件实际协议收发至自有 127 TLS。所有合成查询/模型答复由测试端点限定，不能证明真实模型语义、个人语音或互联网事实质量。父 Python socket 仅允许 127 回环，原 Node 私有 relay 守卫，不宣称 OS 网络隔离。
- 独立 source 创建一个不可复用的本地 scope/开始标记；同一 grant/同一 source，合成实际完整同句喊名后缀和改口，而非逐句 UI 人工提交。原 Host/Assistant/SQLite history、NaturalDshAccess、DshGateway、官方 SDK、PublicSearchRelay 均走真实原有代码路径。测试代码不挂生产入口；原真实 API launcher 默认一根限制不改变。

## 两条场景与原始失败记录
1. **完成→新根→任务在途同根改口（Complete）**：原 A 直接答 1M0S，完成且回待命；同源合成新融合唤醒后 B 不同 root rev1，实际 B Search 已送并持续超过夹具 1 秒无任务 idle，仍 awake/同任务；新完整语段改口 B2 保持 B root rev2，旧 Search 在 B2 root/revision 确立后旧票实时拒绝、再放行，原 TLS 3s 不变。B2 真实合成返回只有其本轮来源、历史 A 保留 reply。预算 3 个 bound turns，4M/2S 实际尝试、4M/1S 验证，原 B Search 已送但结果不采用。未获 root 证据的伪造新根直接拒，不占额度；旧真实假票的本机 POST403 仍不重发、不退额。
   - 第一轮 4.814s 红：独立 QA 错将旧 URL 尾部 B 作为新 URL 尾部 B2 的子串比较；实际正文只有完整 B2 URL 及来源，因此这是断言错误，未执行剩余验收。
   - 唯一一次针对该断言更正为完整 URL 集比较的复验 4.617s 红：上述前段、实际额度 3/4M2S/4M1S 已走过，第四个同句后缀声源事件实际出现 batch_exhausted；独立 QA 误要求该提示**瞬时** awake=false。代码在无任务时先展示额度反馈，再按同一个本地 idle gate 回待命；这不是在途任务被错误休眠。此次未完成第四句零请求和 UI 的全断言，不称该整组通过，不第三次重复。
2. **在途 Stop→同源两个新根→总预算用完（Stop）**：以修正后的无任务 idle 时序独立 1/1 PASS，4.846s。A 已真实发送模型第一段、真实 Search 及模型末段；原 Host task exact Stop confirmed，仅 A 本地撤回；释放在途 A 后其结果不采用。原 source/许可仍有效，下一真实接口合成同句喊名后缀 B 开新 root rev1、真实完整回执；待命后 C 再开新的 root rev1 并完成。三不同根的 SQLite 历史真实并存（A withdrawn，B/C reply）。共享预算 **3 用户轮，6 M + 3 Search 实际尝试，5 M +3 Search 验证，2 B/C 来源回执**；旧 A 末 M 不验证、未重试。第四完整同句后缀实际额度反馈，等待原 local idle 回同源待命，计数全不变、没有新 wire。伪造无 proof 的新 root 和旧本机假票实际拒绝，旧额度不退。源 start/stop 1/1、最终原 worker group inactive；actualASR/KWS/device/provider 全为 0。
3. **同一 Stop 场实际 Host 快照→原 pet.js/task-briefing.js 测试 DOM**：独立 1/1。原 Stop exact 回执驱动旧固定简报出现，被两个新根覆盖之前和之后一直保留，最多三条可见；实际三根历史并存，点旧只开其历史摘要，不展示继任根正文；逐个模拟明确 X 才释放旧泡，X 不产生额外命令；当前 C 来源固定泡可打开准确当前详情，X 后任务仍是原已观察记录。模拟 UI 读取实际原 Host 的合成状态，是真原 JS 但不是真人/物理原生窗体，不虚构进度或替换生产动画。

## 复现（测试专用）
`desktop/qa/audit_native_natural_next_root.py` 和 `desktop/qa/render_native_natural_next_root.cjs` 只供本机合成测试。当前脚本包含最后正确的完整 URL 与 idle 等待，Stop 模式在此版本通过；Complete 完整脚本修正后未第三次重复。本机合成快照文件写入专用测试临时目录，测试后清除，不应存储真实个人档案。例：

```bash
# 从冻结候选所在的项目根，已有锁版 Node/SDK，仅专用合成状态
XK_MULTI_ROOT_MODE=stop XK_QA_SNAPSHOTS=<专用临时目录>/stop.json python3 -B -m desktop.qa.audit_native_natural_next_root
node desktop/qa/render_native_natural_next_root.cjs "$PWD" <专用临时目录>/stop.json stop
```

两种场景都不是本次已获真实服务许可，不代表实际设备/KWS、真实用户交互、完整模型行为、系统执行或多平台正式验收。终态已被接受但真正 standby CAS 尚未提交时若新起声抢先，仍应同根修订；这项边界由 A 另一个真实 SDK 定向回归证明，B 未独立再重复该竞态。真实 launcher 仍限定原明确一根试验，不自动启用多根；备选点球不是此次新根 acoustic proof，最终产品仍待实际接入和用户确认。
