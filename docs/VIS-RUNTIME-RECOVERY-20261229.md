# Stage 9 最终 VIS 真机恢复与旧路径清退门

基线 main 269c425；当前独立 RC.1 真机候选 9cf48f7。负责人 2026-12-29 21:01（UTC+08）同意：先恢复真实入口，亲自查看实际效果，确认后才能清退此前旧视觉与历史产品路线。不可把软件测试视为视觉验收，不清除用户资料、成功证据、许可证、回退能力，不合 main。

## 真实断点

main 的 desktop/pet/web/horizon.js 与目标机恢复 Stage 9 文件逐字节一致；pet.css、visual-refresh.css、pet-interaction.css、pearl-components.css、window-glass.css、black-hole.js、layered-orb.js 也逐字节一致。不是重做设计。main 的 index.html 没有加载 Horizon、未设置 data-renderer=horizon，Host 也未登记 /horizon.js，导致旧绘制入口成为默认。历史 Stage 9 index.html 实际设置 Horizon，并使用最终 K 作为静态无绘制回退；其 bridge.js 另有历史差异，不能整份覆盖主线功能。

复用此前独立候选 5b9771de459ea5e0dc994d398c5a3d65b8930788 的最小 6 文件连接修复：真实 Host 白名单和 QA 观察器提供 Horizon，页面选择最终 renderer，旧 painter 在同一 canvas 前让位。进一步将旧只读 Three/Canvas 预览显式隔离，禁止进入当前视觉；实际生产 Host 的 HTTP 路由测试逐项请求 HTML 引用的脚本和样式，确认返回 200 和字节正确。静态 fallback 对齐 Stage 9 实际 K；不改变交互、任务或权限。

## 当前入口和历史分界

| 归属 | 路径 | 规则 |
| --- | --- | --- |
| 产品权威 | CORE.md、TASKS.md、docs/UNIFIED-PLAN.md、docs/VIS.md、docs/DOT-DEVICE-PLAN.md | 产品、当期任务、最终视觉、实测门分别权威；不得由旧文档替代 |
| 当前 P0 实际入口 | desktop/qa/native_direct_entry.py → desktop/qa/native_official_companion_text.py → desktop/host.py → desktop/pet/web/index.html + horizon.js → desktop/native | 不是老 Go、旧普通/电脑语音入口或只读预览 |
| 首脑与执行 | development/computer-engine-next/computer_engine/runtime/direct_first_provider.py；packages/dsh-companion-bridge | 首脑官方直连、DSH 完整专业执行、Freefall 原生能力；不能另起 Brain |
| 最终视觉 | docs/VIS.md、docs/echo、docs/motion、desktop/pet/web/horizon.js | 27动作、最终光场、真实反馈；旧 painter 当前仅保留兼容与回归，不可当默认 |
| 历史与实验 | 根目录 Go 源和 go.mod（chat.go 直接 embed web/*）、旧 USB packaging/workflow、desktop/pet 旧 painter 和专用 QA、旧架构内容 | 不作为新产品入口；不能不检查引用就移动或删除 |

## 清退计划（本人实际验收后再执行）

1. 确认新启动入口、最终外观、拖动、气泡及实际状态，不只比较静态图。未通过则改代码、复测，不动历史。
2. 清点各文件实际调用者、构建/打包/CI、站点链接和旧回退，区分现行与冻结。根目录只保留权威入口与明确工具适配转发，旧架构快照用固定 commit 保留；消除冲突的“现行”措辞。
3. 旧 Go/USB 可独立归档到明确 legacy 边界，迁移其嵌入 web 依赖与旧构建触发；当前 scripts 按使用者区分，不整体移走。旧渲染器仅待新 VIS 真机验收且独立 QA 路径均明确后退役。删除运行默认路径与删除可回退历史是两件事。
4. 每批独立 Git 提交，检查引用、软件回归、安装入口和用户可见实际结果后交主控合并；最终资料、许可证、Stage 9 与本机工作树不受影响。

## 本轮软件验证（目标 Linux 本机）

- Node Horizon 5/5：27 动作、状态回执、透明边缘、实际默认挂载、旧绘制让位、资源白名单。
- Python 12 项：11 通过、1 原有条件跳过；包含真实生产 Host 本机 HTTP 请求、旧 Three/Canvas 只读预览隔离与 X11 入口回归。
- Stage 9 原件、用户配置及 RC.1 已配置官方工作台保留；未启动实际模型、未采集屏幕/麦克风。**真人可见外观、动作与反馈仍待本人验收。**
