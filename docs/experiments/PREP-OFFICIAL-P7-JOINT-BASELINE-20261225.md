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

## 后继两个片段合取后的联合回归

在上述基线树保留独立证据的前提下，再取 [87c44f49](https://github.com/weiyu199173/KouWen/tree/87c44f49c507a8931ae24b12d61d3badeb7338c4) 私有本机选择器与 [4f48765f](https://github.com/weiyu199173/KouWen/tree/4f48765f2778da0737a6448a9f75578fdd0c43f9) 显式高画质片段。两线含其前序的唯一重叠路径为 `desktop/qa/native_official_companion_text.py`；采用两个精确增量，原 profile witness 与 renderer/quality 参数各自保留，合成 launcher blob `44ec8151a475d6dfdf4f39f1d141856d1984457c`，其余 22 路径全部和各最终上游 blob 一致。合成代码树（强化本测试与此卡之前）`3118ef27fa710eca010306a5f6ec030a150c7ab2`。默认资产、P7 包、原 native、权限、56 项状态不改。高质量仅配显式 Three+锁定归档，默认 balanced；连续自己的可见慢帧可单向降档，渲染失效先退役再回旧单一 painter，无新模型/QA POST/设备许可。私有 local resolver 无公开导航入口、具体官端仍须 live identity/existence/read scope 等证据，不将本机选择事实冒作官方导航。

在此合成代码树曾实际运行 Python 26/26（6.817 s，历史12、resolver9、高档原Host4、前述联合1）及 Node定向13/13（0.459 s，原10+高档3），均无跳过。Python 命令为前述模块加 `desktop.assistant.test_official_desktop_navigation`；Node pattern 加 `selected high budget|actual paired render loop|high allocation failure`。没有重建官方包或安装 SDK。

随后只强化同一新增联合测试，选择明确 high、真实 inert 自有测试进程/虚构官方目录 metadata，原 HMAC/JSONL、SQLite、同实际 HTTP 任务与 reducer 仍不变；实际 **1/1，三个子场景，2.228 s**。完成后 exact 当前 scope 可得到私有本机原 Session 候选，但即使输入合法 row 的新伪导航 command 仍拒绝（409）；原内部本机 forget 撤掉候选/历史，不改变已经发生的合法答复。Stop 后和忘记后的晚到接受均不可选择。没有访问真实官目录、后台应用、模型、录音、画面或输入，也没有实际打开官方 Session。此测试能证明组件间同一个原 Host 的软件绑定，不能证明真实官方导航、设备命中或长时图形性能。

**原生命中的独立对照仍单列：** [2812f187](https://github.com/weiyu199173/KouWen/tree/2812f187a49bd071bba6570fa254e1d63599886b) 是含明确诊断门的独立软件候选，从未验真实设备；不合入本树，不覆盖正式 native。曾有旧原生形状软件修复但现场仍存在点击丢失，不能据单侧 GTK/DOM 事件或 shape 非空断言 compositor 路由。以后获得当次明确许可时，使用同一个 2812 精确树、同一只读预览档和窗口环境，两个明确阶段仅改变 `--hit-diagnostics-gdk-region`（共同 `--hit-diagnostics`；不加 redraw 或其他变量）。每阶段仅一个只读 renderer，另一阶段先关闭前一预览；本人亲自尝试窗口切换后的点击、第二次拖动、边缘及透明空区，验原放行形状不变、不自动提权、不抢焦点、不模拟输入。不观察他人窗口/内容、坐标或全局事件；只核本进程限时固定计数，实际漏点以人的反馈为证，不据成功到达事件冒全通过。失败、未知比例/原生区域更新失效或清退不明都退回旧明确候选；真机单变量证据另审，不让这一档自动成为正式默认。

仍维持开发期间离开真实用户设备/真实服务，待完整批次冻结再由负责人协调共同验收；不得把候选选择当真实 API、麦、屏幕或输入许可。
