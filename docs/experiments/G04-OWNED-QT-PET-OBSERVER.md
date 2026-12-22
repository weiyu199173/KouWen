# G04 · 双同名自有窗和真实桌宠的只读观察候选

基线：测试分支固定父 `70def4e6badbf06d4f5bb095ca04c4d893e28f6e`；核过远端主线 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。原双窗唯一可见消费者是源窗自己的 QLabel，`--evidence-json` 记录的是 Host/源窗投影，不是桌宠 DOM。本改动在已有专用 QA 入口提供独立的、**默认关闭**的桌宠观察面，不改变原报告格式。

## 路线与边界

- 同一个 Qt Application 和不执行系统操作的测试 Host。A/B 仍只有原有固定页面、Win32 前后见证、明确读取和源窗口「停止当前只读候选同步」。新观察面不注册为读取源，不采集输入，不取焦点，不保持双窗 QA 存活；这些是配置，目标机实效待验证。
- 只为第三个窗使用单独 off-the-record WebEngine profile。新 scheme 在创建 `QApplication` 之前配置，handler 只安装到这个 profile；原源窗 scheme 和拦截器不变。`xk-qa-pet://observer/` 的原样产品 HTML、脚本和图像均来自固定资产白名单；同源 GET `/candidate` 是唯一状态入口。没有 HTTP 服务器、设备接口、HTTP / 文件路由扩展、公开凭据、跨源权限或命令、时间轴和 Stop API。导航、方法、路径和媒体权限分别拒绝不匹配请求。
- Handler 使用同一 Host 的相干只读候选投影，重新构建且只传 `{scope,candidate:{id,revision,remainingMs}}`，空候选明确为 null。仅允许原生固定的四个合成 ID，无源文字、标题、平台句柄、语音、任务、模型、用户资料或绝对时间。传统的本机命令、授权和独立 Stop 原样。
- 产品使用的页面、桌宠脚本和候选 DOM/文案/过期函数没有复制到另一个实现。`bridge.js` 的 QA 分支只匹配专用 origin，在任何普通会话初始化前返回；在所有非 QA origin 仍走原授权与请求方式。Qt 用 QIODevice 回复静态字节或 JSON，不从任何来源求值脚本，不把 DOM 读结果反送 Host。
- Qt 参考：[QWebEngineUrlScheme（Qt 6.8）](https://doc.qt.io/qt-6.8/qwebengineurlscheme.html) 区分注册时机、Host 同源和 Fetch API flag；[QWebEngineUrlRequestJob](https://doc.qt.io/qt-6.8/qwebengineurlrequestjob.html) 支持由请求持有的 QIODevice，缓冲区交付后不再修改；[QWebEngineProfile](https://doc.qt.io/qt-6.8/qwebengineprofile.html) 和 [QWebEnginePage](https://doc.qt.io/qt-6.8/qwebenginepage.html) 要求 profile 直至使用它的页面销毁仍存活，故观察面在 Host 和 profile 还在时先 close/deferred-delete；[Qt 窗口标志](https://doc.qt.io/qt-6.8/qt.html) 的非激活/输入/退出属性不等于 Windows 原生验收。

## 目标机手动验证

先在已有资格的专用普通 Windows 10/11 本地控制台运行原先的 `--preflight`。退出 2 请停止。之后用固定版本完整资产运行：

```powershell
py -3 -B -m desktop.smoke.qt_source --confirm-source-only --two-window-preview --pet-observer
```

不与 `--voice-model-dir`、`--evidence-json` 或 `--preflight` 混用。将两个源窗布置在不遮挡观察面的位置。在活跃 A 明确读取，并在桌宠视图目视核对 `QA-ATLAS-01`；从 A 停止候选同步或关闭 A，确认桌宠撤下。然后手动切换 B、重新明确读取，目视核对 `QA-SEEDS-01`。A 的失焦/关闭不可让 B 自行刷新或复用旧状态。最后一扇源窗关闭应释放观察页并退出，不允许用第三窗假冒前台来源。若观察面抢焦点、遮挡来源、页面加载失败、展示超时或退出异常，本轮不计成功。真实画面证明应与旧原生标签的记录区分；不保存个人桌面、语音或源正文。

## 本轮验证和不足

```sh
python3 -B -m unittest desktop.smoke.test_qt_pet_observer desktop.smoke.test_qt_candidate_preview \
  desktop.smoke.test_qt_owned_console desktop.smoke.test_qt_owned_evidence desktop.native.test_owned_preview_preflight \
  desktop.native.workflow_qt_foreground_test desktop.grounding.test_order_pet_preview desktop.test_host
node --test desktop/qa/check_qt_pet_observer.cjs desktop/qa/check_order_pet_preview.cjs \
  desktop/pet/tests/test_review_text_feedback.cjs desktop/pet/tests/test_draft_handoff_feedback.cjs
```

最终 Python 91/91（新增 6/6）、Node 92/92（新增 3、既有 89）。新用例用真实 Host、真实产品 pet.js/bridge.js 和已封装 JSON 字节；原生前台、WebEngine、DOM、时钟与交互是替身。不创建端口进行新观察。反例包括非 GET、非当前 origin、伪应用命令、混入非 QA 候选和私有字段、旧 A 停止/迟回、源关闭、过期/离开页面/断线。普通页面既有用例继续验证其授权/Stop/审批交互。观察面每次完成后才安排下一次读取，未知状态不继续展示；150 ms 为调度间隔，不是实机撤销保证。

此机 Linux 两入口均正确阻断（退出 2），未启动 Qt 或设备；PySide6 和浏览器可执行本体未就绪。Win32 焦点、WebEngine scheme 实际加载、资产渲染和进程退出只能由上述目标机轮次验收。没有语音、真实 OS 执行或产品发布结论。
