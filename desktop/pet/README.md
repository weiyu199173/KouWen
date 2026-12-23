# 小黑洞：角色视图与桌面宿主契约

从原球快捷控件点键盘，在短输入中输入「你能做什么」可检查当前宿主实际配置；旧观察时间轴是独立工程入口，编辑器草稿参数已移除。仅显示、输入或打开详情不授予设备权限。观察页的指针变化仅供回看，不能作为桌宠动作回执。

这是产品共用的角色呈现层，不单独交付为“智能助手”。原创矢量角色只有一个：待命是有眼睛和吸积环的浮球；执行时，只有宿主回报这次执行的真实视口坐标，角色才在对应热点变为助手指针，不更改用户的系统鼠标。没有坐标时只显示执行状态，不编造点击或轨迹。

## 宿主接口

同源加载 `index.html`、`pet.css` / `pet-interaction.css`、`pet.js`、`task-briefing.js`、`task-review.js` 和宿主的 `bridge.js`。角色不读屏、不申请麦克风、不打开模型连接、不注入 OS 输入，不通过浏览器执行脚本命令。界面不是可信的执行器，也不是权限边界。

- `window.XukongPet.render({phase, detail, taskId, x, y})`。阶段：`idle/listening/thinking/awaiting_approval/acting/stopping/paused/done/error`。状态来自宿主；适配器必须将屏幕坐标换算成当前视口的 CSS 像素（左上原点），不能直接传多显示器的全局物理像素。无真实当前目标就省略两个坐标；不要投影派发前的猜测。停止请求与停止回执分开。文字按纯文本显示。
- `render({reminder:{id:正整数,text:字符串}})` 不覆盖任务；`render({reminder:null})` 清除。若用户关闭具备 ID 的提醒，必须等到宿主确认后才清除。球平时独立显示，点击展开快捷按钮；只有按需键盘才出现短输入，点简报定位对应详情。独立任务面板只显示可信本窗有限记录，不声称完整任务树或跨会话历史。瞬时泡同一轨道接续上升淡出，压力到来加速旧临时泡，最多三个可见（含退场）；固定完成/中断/待确认需手动 X，X 仅退出提示、原记录保留，不取消或授权。固定占满时等待。详见[现行交互](../../docs/PET-INTERACTION-ALIGNMENT-20261224.md)。浮球和面板都有键盘入口，详细面板内容可滚动；焦点内 Esc 请求停止或收起面板，并非系统级急停。系统急停必须由执行器另行实现。
- 视图派发到 `window` 的可取消 `xukong-command` 事件：`{kind:'text',text}`、`{kind:'voice_capture',enabled,captureRevision}`（旧 `voice` 仅在未配置语音时显示帮助）、`{kind:'stop',taskId?}`、`{kind:'approve'|'deny',taskId}`、`{kind:'ack_reminder',reminderId,displayedAt}`。宿主接收后调用 `e.preventDefault()`，只代表请求进入处理，不代表执行、授权或停止已生效。宿主必须校验当前会话、任务 ID 和许可范围；任务或授权范围改变后废弃此前的同意。脱离宿主时点击不会假装已经执行。
- 麦克风动作是当前状态的明确开或关，不能用旧请求反转状态。宿主用当前录音状态序号核对；过期返回 409，界面刷新状态，不自动重试。当前文字与旧实验的停止/关麦行为按所述接口；正式语音控制另按 CORE R2：Stop 任务保留待命/权限，顶部临时静音只关闭声源而不停止任务，面板彻底关闭才同时撤本次授权。
- 待命时只显示浮球，不遮住整个桌面；注意网页仅能配置 DOM 命中测试。透明、置顶、拒绝抢焦点、透明区鼠标穿透、DPI 换算等仍须由原生窗体承担。Linux 已有[限定原生实测](../native/linux-overlay.md)，Win11、macOS 和其他 Linux 桌面仍分别验收；不得以原生 UI 或模型状态提示冒充真实系统操作。

## 开源边界

[BongoCat](https://github.com/ayangweb/BongoCat) 是优先复用和验证的原生外壳候选，不是本目录导入的运行时。其[工作区](https://github.com/ayangweb/BongoCat/blob/master/Cargo.toml)拆有 overlay、platform、input、render 与 Live2D 组件；[overlay 的清单](https://github.com/ayangweb/BongoCat/blob/master/crates/bongocat-overlay/Cargo.toml)实际依赖输入、运行时和渲染模块，不是拿来直接嵌网页的通用库。上游的 [2.x 发布记录](https://github.com/ayangweb/BongoCat/releases)声明支持 Win10 1903+ x64 和 macOS 12+ Intel/Apple Silicon，不等于整套助手已支持这些系统。

优先验证原生窗口位置、点击穿透、显示器缩放和休眠恢复，再决定按需移植哪个模块；不启用与授权任务无关的全局按键订阅。此版本界面没有复制上游代码、Cubism SDK、猫的模型或第三方角色。将来引入任何上游实现或模型需分别盘点许可和归属。

## 检查

`tests/verify_pet.py` 使用 Playwright Chromium + 假宿主，覆盖三种视口、断开宿主、显式授权/拒绝、真实目标坐标投影、停止回执和独立提醒。设置 `CHROMIUM_BIN` 可使用现有 Chromium。可选 `PET_SCREENSHOTS` 指向已存在的目录。该检查不测试操作系统窗口、常驻麦克风、真实任务执行或手机连接。

### 已定版的浮球与整窗玻璃

界面使用透明的展示切片：主体、吸积盘、眉眼相互独立。随真实状态和窗口内操作变化；设置只作用于现有窗口，不授权任何操作。私聊中的参考原图、逐态试播控制与固定示例回执不随应用发布。图层不可加载或系统开启高对比时使用简洁图标。浏览器可显示后方界面内容的玻璃合成；不把它当成 Windows 或 macOS 能透出其他应用的系统级证明。

启动真实本机 Host 的显示与授权回归（不会调用桌面执行器）：
```sh
PYTHONPATH=. python desktop/pet/tests/check_approved_presentation.py
```
已安装带浏览器沙箱的 Chromium 时，可以通过 `CHROMIUM_BIN` 指定路径。Windows 11、macOS 的当前目标机验收和旧 Win10 兼容对照仍需各自真实交互桌面；当前记录不等价于系统签名、麦克风或原生材质通过。

**最新正式呈现目标（未完成接线）：** 实际任务状态才驱动原屏缘/顶部黑洞高亮，左临时静音/恢复、右停止操作（静音也可达），不以模型文字或历史 demo 模拟接管。操作结束且仍静音时，独立极小状态条固定输入法附近，不随球移动，等待本人恢复；仅需要时出现。原球仅负责语音开/授权/彻底关闭及既有文字、任务导航；按 [交互契约](../../docs/PET-INTERACTION-ALIGNMENT-20261224.md) 联验实际原生界面，不重新实现角色。
