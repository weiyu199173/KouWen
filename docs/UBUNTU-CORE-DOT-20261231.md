# Ubuntu 核心候选与本机交接

仅限独立联调。未验收、未合入、未发布。运行源锁定在 `453904279e02a72fd76f56b38d0299f59e462559`，分支 `agent/review/ubuntu-core-20261231`。后续纯记录或测试变更见末尾。

## 审查结论

基于 `97318216cd813ce4ec7d9c40148aeb005edf79bb` 新建独立工作树。共同祖先 main 为 `0f85dead941aba1d42c23cbda7db4dc109bd15bc`，与真人里程碑 `32dc33cee4be593b36c17929ab3c5b21b65351f1` 的变化只涉及文档。两次失败的运行源分别是 `3f9af6c28e5baedb33cead72e32fb40d45993331` 和 `ac6f852e4b75507b5f62757050fb8f0d0bfd4bcc`。分支末端还包含记录，不能把末端当运行版本。原始证据见 [失败记录](C3-INPUT-FOCUS-LIVE-20261231.md)。

保留已验收的语音入口、代次、任务交接、撤权及物理释放。一次完整转写和键盘终稿经 Host 同一入口，最新指令截断旧计划。原会话通过 first_decision 发送获准的同一 JPEG 和文字，云端决定 A 或 C。C 通过原调度器、SessionSeed、原生 Client、XTest 和新帧重新规划。新意图不应等旧动作释放才能送模。键鼠派发仍需实际输入范围、未撤权、最新画面、目标及释放证据。ACK 只证明机械环节。DSH 的专业委托保留在独立入口，本次直接 ASR 的 C3 启动参数按现有契约禁 D。未修改 VIS 主题或新增模型。

| 回滚提交 | 修改和证据 | 局限 |
|---|---|---|
| b46c68a | 保留 47ed7fa 之前的全画幅面积缩放，按源宽高与 cap 取整。prepare_engine 修复归一化 1000 被截为 999，使用整数除法。c3_x11_mark 的点与 XTest 共用中心映射后 floor。帧工厂 16 项通过 | 该端点修复覆盖打包版 Freefall 的所有 norm1000 指令。没有修改上游目录。ROI 是同源细节观察，不能直接拿局部像素点到桌面。未实测真实双屏、旋转或热插拔 |
| 2e84340 | 旧代码每次非终止中断都清屏，包括输入交接。移除该隐式清除，保留 Esc、Stop、显式擦除、范围和画面失效清除。检查自有像素图的墨迹采样、映射、空输入区域，记录寿命。核心 5 项及独立 Xvfb 像素检查通过 | 历史五次 ACK 没有类型与寿命，无法倒推出当时实际消失原因。圈 10 秒、其他墨迹 60 秒。应用切换时旧墨迹可保留至清除或到期 |
| a6368a4 | 旧 AT-SPI 命中测试越过 GTK 编辑框，把标准空引用 /org/a11y/atspi/null 当成控件，下一步 GetRole 失败。保留最后一个真实对象，根节点仍可走原有有限搜索。保留密码、窗口、字段、元数据及派发前复核。GTK 两进程实收输入和文档换行 | 不证明用户浏览器也返回该路径。普通输入框不能推断可提交，地址栏 Return 仍须正向导航语义。无证明时拒绝该次按键，不能当作用户拒绝授权 |
| 965b3f7 | 审查旧 A 实验后保留原鉴权、帧绑定、严格批次和回执协议。消除竞争的纯文字模板，默认 A 自选位置、布局、清除及 13/18/24 磅，禁止物理指令。经 first_decision_ipc 到独立 answer_overlay，再到 XShape/Pango。原生队列无活动任务仍有真实墨迹，Stop 还原背景 | 仅获准的 Linux C3 选屏与文字能力，最多 8 行，Unicode 公式。无画面沿用文字回答，映射失败可查详情。多行顺序执行，后行绘制失败可能留下前行。无法保证模型必选布局、遮挡合适或用户看到 |
| 91cd2f2 | 仅显式启用时转发词表内焦点阶段、墨迹数量及寿命。安装后测试拒绝未知、截断和超长字段 | 不转发任意子进程错误内容。原生最后查询阶段不等于完整输入许可 |
| 6c55f16 | 修复两组旧测试缺失的未激活状态字段。首次引擎发现 5 个初始化错误，修后两模块 11 项通过 | 仅测试构造器，无生产放宽 |
| 3abbdb4 | 新增私有 Xvfb、D-Bus、GTK 受控靶标和实际 JPEG 测量，见下 | 仅软件测试，测试颜色定位不会进生产 |
| 964b446 | 复现旧版 V2 非试验多目标调度在新任务获选后仍因备选 prior_c 拒绝。只允许同权限、同范围、精确旧任务终态核验、不同的新任务绑定。原 V2 与调度 12 项通过，包括结果未知拒绝 | 不改变 C1、C2、C3 试验的接管和释放要求 |
| 4539042 | 补齐 Host 测试中的 GTK 优先级和初始视觉选择。系统 Python 的对话框测试及选屏范围两项通过 | 只改测试 |

先正常退出本候选，保留原有人验安装。整轮回滚直接选回里程碑的独立安装。单项回退在另一个新分支执行 `git revert <表中提交>` 并重新构建，涉及同一文件的后续测试先逆序回退。不要 reset 其他工作树。

## dot 独立构建

在已有仓库根目录运行。需要已验收环境等效的 Python、Rust、GTK3/AT-SPI、Pango、中文字形、XTest、XShape。测试另需 Xvfb、xauth、dbus-run-session、Pillow。使用新目录，绝不复制密钥或写旧安装。固定依赖如已有干净校验副本可从本地 clone。

```bash
set -eu
umask 077
unset CARGO_TARGET_DIR
ref=agent/review/ubuntu-core-20261231
sha=453904279e02a72fd76f56b38d0299f59e462559
git fetch origin "$ref"
git merge-base --is-ancestor "$sha" FETCH_HEAD
D=$(mktemp -d "$HOME/kouwen-review.XXXXXXXX")
git worktree add --detach "$D/src" "$sha"
cd "$D/src"
test "$(git rev-parse HEAD)" = "$sha"
E="$PWD/development/computer-engine-next"
cd "$E"
git clone https://github.com/walidboulanouar/freefall upstream/freefall
git -C upstream/freefall checkout --detach 9c899c04a16f013cac4e5ec325580dcf4c4253e4
git clone https://github.com/MiG-NJU/MiniSkydive upstream/miniskydive
git -C upstream/miniskydive checkout --detach ea8252910bd03098c0fe0563aabea74e0f2f65fd
python3 -B -m computer_engine.runtime.prepare_engine "$D/engine"
python3 -B -m computer_engine.native.linux.prepare_owner_stage "$D/native"
python3 -m pip wheel --no-deps --no-build-isolation --no-index -w "$D/wheels" "$D/engine"
python3 -m venv "$D/brain"
PY="$D/brain/bin/python"
"$PY" -m pip install "$D"/wheels/freefall-*.whl
mkdir "$D/home"
cd "$D/native/upstream/freefall/clients"
cargo build --locked --release -p freefall-linux
BIN="$D/native/upstream/freefall/clients/target/release/freefall-linux"
sha256sum "$BIN" "$PY" "$D"/wheels/*.whl
"$PY" -I -B -c 'import computer_engine.runtime.answer_overlay as a; print(a.__file__)'
cargo test --locked -p freefall-linux -p freefall-client-core
cd "$D/src"
SITE=$("$PY" -I -c 'import sysconfig;print(sysconfig.get_paths()["purelib"])')
export PYTHONPATH="$SITE:$PWD:$E:$E/tests:$E/upstream/miniskydive/src"
bash "$E/tests/run_core_xvfb.sh" "$D/native"
python3 -B -m unittest tests.test_answer_ink tests.test_native_frame_factory_regression desktop.qa.test_first_decision_host
```

Host 的 python3 使用本地已具备桌面依赖的同版本解释器。新 venv 仅用于独立 Brain。按已验收工具链补齐 ASR、MiniSkydive 等依赖，不能把系统 Python 冒充已安装引擎。若 Cargo 设定了共享目标目录，先在新 shell 中取消 CARGO_TARGET_DIR，确认哈希指向本次实际产物。软件回归失败先定位，不启动真人轮。

## 本机启动和记录

检查系统确为 Ubuntu/X11、没有并行测试实例、所选回环端口空闲。核对本次 Git、wheel 安装文件、解释器、二进制、实际运行路径和散列。禁止打印密钥、完整环境或命令行中的私人路径。用下面的预检选出已授权显示器，不取默认第一屏。

```bash
BIN_HASH=$(sha256sum "$BIN" | cut -d' ' -f1)
PY_HASH=$(sha256sum "$PY" | cut -d' ' -f1)
python3 -B -m desktop.qa.native_direct_entry --native-list-owner-displays \
  --native-owner-executable "$BIN" --native-owner-executable-sha256 "$BIN_HASH"
```

ID 和 SIG 来自当前已授权显示器，PORT 来自本机空闲端口，PROFILE 指向已有受信任的 Assistant 私有配置文件。沿用本机原接收方和密钥注入方式，不把配置、屏幕、录音、对话或原始日志带出设备。

```bash
KOUWEN_CORE_METRICS=1 python3 -B -m desktop.qa.native_direct_entry \
  --confirmed-native-continuous-preview --native-direct-asr --native-disable-d \
  --native-c-trial voice-keyboard-goal-c3 --native-x11-preview \
  --native-display "${ID:?}" --native-display-signature "${SIG:?}" \
  --assistant-profile "${PROFILE:?}" --native-engine-home "$D/home" \
  --native-owner-executable "$BIN" --native-owner-executable-sha256 "$BIN_HASH" \
  --native-brain-python "$PY" --native-brain-python-sha256 "$PY_HASH" \
  --native-brain-port "${PORT:?}" --local-aggregate-timings
```

麦克风由用户本人开关，保持首次知情授权、撤权和 Stop。禁止 --submit-once。外发、付费或破坏性操作先确认。用户自由发令。仅保留聚合数字与技术枚举，不重定向整份 stdout/stderr。逐轮记录时间、运行 SHA、产物哈希、匿名反馈、CPU/RSS、Host 排队和模型首 token P50/P95、ASR HTTP/终稿/接纳、A/C/D 请求与终态、代次、抢占、暂停、恢复、释放未知、点击/输入/Return 的提议、派发、ACK、新帧和模型整体目标判定，另记用户实际结果。

- 在非私人测试画面自由问答、讲解公式，核对 A 的 aInkPlan、aInkOmitted、aInkMapped、aInkFallback、字号位置、穿透和完整详情。分别核对圆、五角星、箭头、中文、公式、保留、清空和 Stop。kw_ink 的 kind、mapped、lifetime_ms 与用户可见性分列。
- 使用无私人数据的编辑器、空白浏览器和受控目标，区分模型定位、真实落点、kw_focus 查询阶段、焦点回执、原生 type/Return 和应用内容变化。切换应用后旧字段必须失效。不能用点击代替输入，不能把文档换行代替地址栏导航。
- 测试连续浏览、快速改口、跨应用、暂停和继续、开关麦、断流恢复、撤权与 Stop。旧请求拖住或旧 ACK 迟到时新意图仍能成立，释放后从新画面规划。DSH 在独立受信入口另测，不在此入口冒充已启用。
- 逐项标记软件通过、真人通过、真人失败、仍未验证。反馈失败时保留本轮计数与层次，先复现再修复，重跑关键回归后再约真人。未获本人明确认可前不合并、不发布。

## 云端运行证据

2026-12-31，Debian 13 x86_64 隔离环境。没有访问本人桌面、麦克风、私人内容或真实模型凭据。没有启动用户安装。原生测试使用自建空白 Xvfb 和专用 D-Bus，合成 GTK 内容仅在内存中测量。云端哈希用于追溯，不应作为 Ubuntu 重编译后的预期值。

- 从上述源的原生代码生成锁定 Rust 工程，构建 dev 模式 X11 可执行文件 SHA-256 `57edba9fb3ae1e902898535177d1b7ba6242c3cc3327aa5de8055d5d70d36ae2`。后续改动仅 Python 与测试。真实 Host 元数据入口列出隔离显示器 1440×900，比例 1。未构建 Ubuntu release 安装包。
- 打包 Freefall 0.3.1 集成 wheel SHA-256 `c9feabeee94d5470ef358879ab91d815d80535658a38989a285023f18c89452a`。隔离安装后包内 209 个 Python 文件逐字节一致。上游包号不是产品发布版本。
- 真实 GTK 方块中心 (1132,618)，原生抓屏、全画幅缩放、JPEG 1280×800、测试用颜色质心归一化 (787,687)、生产解析器像素 (1007,549)、原生 Mapping 和 XTest 后实际 (1133,618)，GTK 收到点击，横向误差 1、纵向 0 像素。另测 3 组映射各 21 个规则点，采样最大轴误差均为 0。只有第一组是实际全屏尺寸，其他两组用于非零原点及不同缩放的映射实验。不能据此推断实际模型定位误差、全屏任意位置或其他设备的误差上限。
- 键盘先复现空引用导致没有普通证明，修复后 GTK 输入框内容匹配。一次普通搜索框因没有正向导航属性拒绝回车，未放宽。测试改用第二进程的真实多行编辑控件，鼠标切换焦点、旧证明失效、新文档证明复核、Return 形成换行。一次并发负载时 editable focus changed 拒绝了输入，未证实根因。三次复跑及最终隔离脚本通过。未验证浏览器地址栏提交、快捷键切窗或中文输入法。
- 圈、星形折线、箭头、框、中文与公式逐项比较隔离显示的根像素变化。检查空输入区、不移动鼠标、撤销、擦除、清除、Stop 和画面失效。第一次把鼠标测试与墨迹测试并行，指针不变断言失败，此后隔离脚本串行。A 测试使用合成 Client 会话与内存传输，命令进入真实 Linux X11 绘制后检查像素变化及 Stop 还原，没有调用物理输入。不是 DeepSeek 真人会话。

### 回归范围与失败记录

测试集有交集，不累计。软件测试包括已有的合成语音、模型协议、接纳与释放夹具。未用夹具作真人或真实云端证据。

- 原生核心与 Linux 分组执行，最终 Linux lib 普通组 164 通过，5 项隔离测试另跑全部通过。此前核心和 Linux 联合运行 408 通过、3 忽略，随后增加隔离测试。VIS 指定 Node 五组 127 通过，DSH companion bridge 27 通过、1 跳过。
- 引擎源码首次 946 项中 5 个旧夹具初始化错误，修复后相关 11 项通过。安装包优先的发现运行 889 项中 10 个导入错误，原因是只包含 runtime 和 speech 的 wheel 不携带源码 CI 和跨平台模块。这 10 个模块改用源码路径后 68 项通过。Host 首轮 575 项有 5 失败、7 错误、55 跳过，涉及缺少 GTK 和 Node 依赖、旧夹具、V2 第二次 C 和超时。依照 packages/xk-agent 的锁定依赖补齐可选原生组件，使用系统 GTK、修正夹具与 V2 后，失败组分批复测通过。独立 Team 发生过改口超时，最终 5 项通过，DSH 会话观察 2 项通过。未证明高负载稳定性，未在最终版本重跑所有平台的完整发现集。
- 最终 wheel 优先的关键回归 322 项通过，包含 A、旧 C、V2 C/D、连续语音、授权、Stop、任务代次、队列、无画面和覆盖层测试。dot 复核可从源码根目录按下列命令执行。运行 SDK 测试前仅在新工作树的 packages/xk-agent 内执行 `npm ci --ignore-scripts --no-fund --no-audit`，保留本机平台的可选依赖。

```bash
python3 -B -m unittest \
  desktop.qa.test_original_v2_c_d_joint \
  desktop.qa.test_original_native_c_joint \
  desktop.qa.test_selected_target_scope \
  tests.test_direct_c_original_scheduler \
  tests.test_keyless_first_relay_regression \
  tests.test_answer_ink \
  tests.test_native_owner_process \
  tests.test_owner_generation \
  tests.test_native_frame_factory_regression \
  desktop.qa.test_first_decision_host \
  desktop.qa.test_c3_no_frame_intent_host \
  desktop.qa.test_c3_cloud_wait_host \
  desktop.qa.test_c3_latest_physical_host \
  desktop.qa.test_native_c3_goal_host \
  desktop.qa.test_c1_pending_stop \
  desktop.qa.test_native_direct_asr_p0 \
  desktop.qa.test_persistent_interaction_consent \
  desktop.qa.test_native_first_application \
  desktop.qa.test_native_ordinary_cloud_pipeline \
  desktop.qa.test_native_ordinary_direct_audio \
  tests.test_c3_generation_fence \
  tests.test_direct_c_keyboard_scroll_trial \
  tests.test_direct_c_voice_keyboard_scroll_trial \
  desktop.qa.test_first_turn_metrics \
  desktop.qa.test_native_first_resources \
  desktop.qa.test_direct_native_launcher
node --test desktop/pet/tests/test_{horizon_crossplatform,pet_split,supervised_stop_receipt,vision_review_panel,voice_attention_visual}.cjs
node --test packages/dsh-companion-bridge/test/*.test.mjs
python3 -B -m unittest desktop.qa.test_native_voice_team_host_independent.IndependentOriginalVoiceTeam desktop.qa.test_natural_voice_team_gateway.GatewayVoiceTeam
```

**仍未验证** 本候选没有真人结论。上次真人通过只属于里程碑，后两版均为真人失败。用户报告与实际运行数字必须相互核对，不以一次机械回执、屏幕映射或软件用例数量宣布用户目标完成。
