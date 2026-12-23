# 单次真实视觉批次准入准备（尚未调用）

用户准许的范围：官方 `deepseek-flash`、只传本次专属虚构测试窗操作前及操作后必要两幅图，最多两次 Files 上传尝试＋两次 Messages 判断，
每次输出最多1024 token／思考关闭；同域原图404内联才允许，不自动重试、不跳转、其他窗口及真人原音不外发。Files 请求7天过期，服务可能留存和计费，停止不能追回已送达内容、不承诺美元硬上限。官方接口 [Vision](https://api-docs.deepseek.com/guides/vision/)、[Anthropic](https://api-docs.deepseek.com/guides/anthropic_api/)、[Files](https://api-docs.deepseek.com/guides/files_api/)（2026-12-24查阅）。原锁SDK通过本机中继，不会直接得到真Key或默认真实目录接口；本次真出口只固定 `https://api.deepseek.com/anthropic/v1/files`、
`/anthropic/v1/messages`。只有主控独审通过、明确向用户指示后才可启动真实服务，普通 CLI 默认不变。

## 独立实证与调整

上轮同一 original Host + 公开样音真ASR/假目标正常及Stop均通过（1d7b3eca）；此次独立真实Linux私有 Xvfb 组合只尝试一次，首轮实际55PCM/1 point/1原窗backing grab，0完成的点图/ASR、point_missing、source released=true，只有初始本机虚构1 Messages，没有Files/视觉判断/点击。没有模糊拒绝当成成功；独立定向一次实际 Window.pixels 45.282ms、ForegroundScreen 总57.356ms、原120ms等价新鲜度守卫未触发，不能认定单纯像素循环就是先前组合失败原因。保留真实点指认未验，不降低门。负责人已批准首轮改为本人**直述明确目标**，原语音开启/原本机草稿/本人逐字核对后的原本机委托；不要求假脚本指出“这个”，也不把真人语段与虚构样音等同。必须本人亲自开麦，无自动监听，不将原音上传。

新代码从 1d7b3eca6b9c2d9c47103e26383d15f9ffb6730f 独立开发，C
本机口述委托出生组件 68b7e858397f29c487e96b853c4ff4551f47cc8a 的两个
精确文件（local_voice_goal.py/test_local_voice_goal.py）。本人原麦按钮 →
原 VoiceController 单次听写（实际发生 Capture 开始/读取/释放后本机 ASR） →
本页真实领取 exact 草稿 → 可由本人明确编辑或点本次固定目标修正 → 再发送确认。
没有自动改稿/发送；普通输入、旧稿、无本页 take 对应票/错目标拒绝。
原真实 delegation.start(source='voice') 在原 Host 内仅本机成立；
无真实文字 model ask，未发送图就保持本机核对状态。真实 Key 不等于授权。

- `VisualBatch` 单独scope + 同档案/根task/rev、原实际本机语音确认见证与实际自有窗、
  启用后120秒固定批次，不续、取消/失败/未知不重发。一次明确点击仅实际浅色按钮区域，
  不是该窗内任意操作，实际原ForegroundScreen/DispatchReceipt仍核当前目标、逐步许可以及
  新鲜图和源owner。模型自行提议坐标；错区域/提前done拒展示可批准；后续必须实际独立
  新像素、确切红→绿本地marker及真实模型判断，本人另行核实才是目标达成。
- 实际原中继为每轮建立单用的本机凭据和净化唯一当前图，保留原 page/owner 50 ms
  与scope有效性；最后HTTPS request之前同一批次原子计数，连接后撤销零写入；
  已尝试/未知不返还；原文件路由成功参考/404同图内联、其它状态中止；
  重建出站 Messages 固定1024、显式 `thinking:{type:'disabled'}`、无tools和多余payload；
  过滤原路径字段、净化元数据，禁止真实Key经 SDK/页面；成功响应反射真实凭据则拒。
- 独立合成断言与真实 SDK 路径（真TLS构造截回127、无DNS或真实服务）：
  A 11/11初始共享计数/原固定接收边界，新增最终guard/本地voice/launcher纯专项13/13，
  原JS59/59（含本窗取稿后显式修正及离页失效）。
  C本机实际Capture替身/VoiceController/SQLite生根5/5。B独立真锁SDK+本机受控替身：
  正常200/404各2F/2M、1024/off/no tools、第三拒、未确认voice零TLS；
  连接后撤回1TLS但0F/M；307仅1F/0M；逐步拒1F/1M/0输入；
  未知1F/1M/1尝试无提交；无变化1F/1M/1提交但未核实。
  B首轮5/8有3项过严假设抛异常而实际正确stopped，保留，定向修测试3/3。
  最终追加按钮/独立marker核3/3，正常2F/2M、合法单击、另行确认，错误1,1与提前done各1F/1M、
  0可批准/0输入。均非真模型、真人声或共享桌面，集合重叠不叠加。

## 受控本机准备与执行（尚未运行真实批次）

仅用 C 已冻结公共资产缓存 `$HOME/.cache/kouwen-qa-voice` 的
PUBLIC-ASSETS.json SHA256 69f7928100484562c7e747d3b3d52e514514ee97de2f9cfe21b3b75c586af3e5（997项）。
启动前重新核目录/文件集合、每一size/hash、精确库链接，拒额外途径。
可信官方Node24.22.3与锁包、临时签名来源Xvfb/Xauthority仅本机独立准备。仅就绪检查，不打开界面、设备或凭据：

```sh
assets="$HOME/.cache/kouwen-qa-voice"
python3 -B -m desktop.qa.real_visual_batch_launcher --check-assets \
  --voice-model "$assets/model" --asr-deps "$assets/python" \
  --voice-native-libs "$assets/native/usr/lib/x86_64-linux-gnu"
```

真实运行需主控再确认实际启动时机：同一命令**去除 --check-assets**。
原实际桌面 GTK掩码Key弹窗只由用户输入；明确勾选本次范围。程序不获取剪贴板或打印Key。
只经匿名pipe交新独立会话的私有tmpfs worker，SDK只见自有relay临时key；
不继承旧真实HOME、Key、代理、Node调试选项，关闭core dump；结束清理自建0700临时目录，
不保证同UID/root进程或swap物理擦除。用户从真实普通GNOME桌面看到**原小黑球**
（仅原 renderer outer，不另立Host），同一私有唯一原Host和专属虚构目标在原 guard 认证的
隔离 Xvfb worker。没有修改全局DISPLAY、XAUTHORITY或系统设置，无共享桌面采集/输入。
两条私管：只有初始化经私管返回同一 localhost 端口与随机短会话token供原 renderer，
无打印或外部浏览器；原 native 右键关麦、unmap/load失联/renderer退出为只撤权M/EOF，
首页未启麦时初始load M不虚构撤回，启麦后M或EOF立即停止批次/撤销原稿和本机委托；
真语音与输入均须本人原按钮。真实目标在该私有显示中，不是用户普通应用，原pet展示
当前独立pixmap；用户不需要切到隐藏的私显窗口。实际修改仅真实自有目标一次click，
终态原固定气泡，必须另行用户确认独立新图。没有编排程序代点/模拟输入/代开麦。
报告只计实际请求尝试/已核实响应、真实自有点击事件、是否真实语音出生、释放结果、终态。
未证回执/费用不能说没有发生，不重试。无完整终态则不能报真实闭环通过。
