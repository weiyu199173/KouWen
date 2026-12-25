# P7 联合候选基线 · 软件证据与后续共同验收卡（未发布）

## 锁定范围

- 基于 [adc6d0f](https://github.com/weiyu199173/KouWen/tree/adc6d0f090c6f2b12340bdcf4a32fe7b38f22a60)。
- 精确合取 [023841fa](https://github.com/weiyu199173/KouWen/tree/023841fa77290d86153279e73108c8b75b054fcf) 的官会话本地历史关联（5 项路径）及 [2df45f2f](https://github.com/weiyu199173/KouWen/tree/2df45f2f063dd7f9962f8618c02b4087740718bc) 的 P7 显式 Three 渲染接缝（13 项路径），二者无路径交集；18 个源 blob 全部逐项核对。未修改两个片段的生产实现。
- 合取后的代码树（增补本卡和联合测试之前）为 `ca70a21ecff6c8a174bd367dbb6fb95ae6bddb3d`。原 P7 插件目录、原 native 载体、默认 HTML/CSS、CORE、TASKS 及状态表 byte-identical；不将历史关联转换为任务权限或新增实际导航。原默认 WebP、独立显式 Three 及已知安全边界不变。
- 后继 resolver、高画质显式档、GDK 原生命中和连续会话候选各自保留；不在此合取中启用，不能冒称已完成真人验收。

## 云端软件回归（仅虚构数据）

固定官方 Three r180 归档按仓库既有 SHA512、长度、两个模块及 MIT LICENSE 逐项验证。原 P7 语义模型、真实官方 App、音频设备、拍屏及输入未启动；不使用实际账户或凭据，不安装新的官方 App/SDK。使用临时虚构 SQLite、数字 127 HTTP 和明确替身的官方端/OS peer identity。

```sh
KOUWEN_THREE_QA_ARCHIVE=/absolute/verified/three-0.180.0.tgz PYTHONDONTWRITEBYTECODE=1 \
  python3 -B -m unittest -v desktop.assistant.test_official_session_history \
    desktop.qa.test_paired_real_three_renderer
KOUWEN_THREE_QA_MODULE_DIR=/absolute/verified/r180-modules \
  node --test --test-name-pattern='opted-in actual paired renderer|explicit startup holds original art|actual official voice shape|official voice stale/unknown|real official idle exposes|Three motion|one actual Three axis|motion serial|seeded idle' \
  desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_three_orb_controls.mjs
KOUWEN_THREE_QA_ARCHIVE=/absolute/verified/three-0.180.0.tgz PYTHONDONTWRITEBYTECODE=1 \
  python3 -B -m unittest -v desktop.qa.test_paired_three_history_joint
```

实际合取源码：Python 15/15（历史 12 + 原 P7 渲染 3，3.245 s），Node 定向 10/10（0.389 s），均无跳过。另新增一个联合测试（三个真实软件子场景）1/1（2.290 s），验证原 CompanionHost 和 ask/JSONL/HMAC/receipt 路径不改，由实际公共 HTTP 命令及状态驱动原视觉 reducer：

1. 创建 Session 不算受理；同源真实协议 input_accepted 才产生精确 task/revision/turn/epoch 的本地关联。等待、思考、真实形状的终端回执对应且完成脉冲一次。
2. 原 Stop 从 HTTP 进入，撤权后关闭替身通道，等待原 ask finally；晚到答复不产生 Posts 或完成脉冲。已知历史状态仅 withdrawn，第二次超出 one-shot 的任务拒绝。
3. 按原本机历史接口忘记后、旧受理与终端晚到：原合法在途任务仍可完成，但旧观察不可恢复，关联及历史为空。没有公开 sessionId/stamp；视觉 reducer 输出只有固定 mode/transition/completion 字段。

上述是实际软件证据（非实际模型、设备、官 App、系统图形/鼠标路由或 GUI 体验）。前两个独立片段的原真实软件失败及资源限制见各自档案，不覆盖历史。

## 下一次共同验收卡（待确认，非追加权限）

开发与预验使用隔离环境、虚构数据、固定锁和一次性受控原入口。**未获新明确授权，不接真实设备、真实模型、真实文件、实际账户或用户内容。** 下一批其他可合入小片冻结后重新核对完整提交与实际入口，再安排共同验收。档次/renderer 选择和历史关联都不是设备许可；每个实际范围、来源、操作目标、费用、退出条件由原权限流程明确确认。

| 检查面 | 可见或实际证据 | 不通过时 |
| --- | --- | --- |
| 版本、单一宿主、回退 | 精确候选、单官任务宿主/单球；默认旧档不加载 Three，显式档只加载一套锁定资产，故障安全退回 | 不混装、不盲重试；回到已知版本/默认档 |
| 视觉及输入命中 | 实际窗口由人验证跨屏可用区域、边缘、窗口切换后再次点击/抓取；透明区不抢输入，真实 Stop 可点；用已知归属的聚合性能数据，不把 draw 计数冒显示帧率 | 关闭出现故障的独立候选；不得扩点击区域、模拟鼠标、抢焦点或默认启 GDK |
| 官方关联 | 真实同一次官会话/原 Host；会话创建与当前受理分开，旧/未知/不同 epoch 不导航不恢复；保留同会话工作区 | 拒绝未知、停在原工作区和原权限，不建第二 Agent |
| 原语音、任务、反馈 | 经明确批准的当前 scope：完整语段、同一任务、实际回执与真实状态、正常和 Stop/撤权；非本批已连接的改口/连续能力仍单列 | 未确认停止不再派发；晚回不能假完成。明确局部失败，不以重复模型请求冒修复 |
| 看、操作、核验（独立门） | 仅当原任务范围另行获准：同一受信 owned source、实际一次动作、独立新帧核验、原球同次反馈 | 不给屏幕/输入/工具默认权；未知执行不补发，终止该能力 |
| 历史与隐私 | 原本机隔离档案；忘记只影响当前本机观察，不删官资料；不从实时、历史、动画或诊断推断新授权；保留失败脱敏分类 | 无原用户内容上传/提交；缺失信息保持未知 |
| 收尾 | 真实批准的输入/声音/任务与进程清退状态，确认无残留接管；区分未测、失败及实际成功 | 只处理已知自己的进程和队列，未知待核，不重发 |

本卡仅作为待联合收敛的测试核对清单，不改变七阶段 56 项、CORE R7、既有验收状态，也非正式发布结论。
