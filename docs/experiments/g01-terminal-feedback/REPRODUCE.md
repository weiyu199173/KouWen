# G01 · 试指后直接口头排除/取消的主线对照

基线 e56d874600a183a81d4884b2e1f1d7ddb839284d，检查接线 0e17a251cf9107cb922bc6e39b4b305818fc7a19。源码固定到 source-blobs.txt 的完整 Git blob。候选只修改 desktop/pet/web/order-demo.js，不改语音、权限、时限、任务、接口、其他脚本或视觉。

## 复验

    python3 -I -B verify_sources.py
    python3 -I -B run_order_voice_qa.py --case all
    python3 -I -B run_order_voice_qa.py --case all --candidate
    cd source
    python3 -B -m unittest desktop.test_timeline desktop.voice.test_controller desktop.voice.test_mic desktop.voice.test_partials desktop.grounding.test_order_turn_cancel_v2 desktop.grounding.test_order_turn_replay

把本实验目录复制到仓库外的空目录再运行。用 git --no-replace-objects -C /path/to/repo cat-file blob e56d874600a183a81d4884b2e1f1d7ddb839284d:<path>，按 source-blobs.txt 放到 source/<path>。把本候选分支的 desktop/pet/web/order-demo.js（blob c63c958f9c9605b29c2898444470839887d9b1a4）复制到 candidate/desktop/pet/web/order-demo.js。不要把候选叠进 baseline 的 source/。无需联网或把复制的源文件提交回仓库。

## 证据

一场使用同一真实 Host、真实 Capture/VAD/VoiceController、真实 Timeline，Python 内存调用真正授权 Handler。Node 加载未改 timeline.js 与对应的 order-demo.js；几何、鼠标、时钟调度、ASR/PortAudio 和 fetch 由本地夹具控制。页面仅核对内置虚构订单坐标与行号。不是浏览器渲染、真实麦克风、系统控件、外部任务或网络认证验收。曾尝试 Playwright 的主线 Chromium 用例，此环境的 Chromium 启动器指向不存在的可执行文件。Python 3.12.16 / Node 24。

- 正例：强唤醒后的「帮我选这条」确实核对 A；重复发起有效的 A 核对，真实 Host 已返回正确 A，但夹具暂扣响应。后续「不是这条」「这条，算了」确实产生 Host 枚举。两种终止后交付 A 都回不来；重指 B 后的新确认可达，旧枚举重发不清掉 B，P 仍可本地核对。只产生本地只读探测和每场一次显式测试开麦；任务、执行调用、订单写入及外发均为零。
- 基线：重指 A 后两个提示都正确；不重指时 0/2，语音 cue 真实存在，但下一次强唤醒的普通终稿已清空 point/waiting，用户看到通用「请在明确唤醒后重新指向…」而不是排除/取消反馈。候选不重指也 2/2；不会使用旧 A 的几何、现有鼠标位置或开启新的本机探测。
- 独立旧解码：先给出实际部分稿（不进入 cue），待终稿转写被替身挂起时移走指针，恢复真控制器后真实 A 的 select 不查。B 在等自己的终稿时注入原样旧 revision，旧 A 不查；B 自己的真终稿正常。乱序元数据另作注入，不伪称串行控制器能自然并发两个 ASR。
- 拒绝对照：缺设备时钟、没有稳定指向、布局重排中的合法旧响应、注入错误布局回显、断线、收起重开、错误会话、无先前核对、枚举不相邻、超过既有十秒有效期，都不能靠旧内容得到目标或无依据的终止反馈。

## 候选边界与代价

只有最近真实发起过只读核对（只保留时间，不保存订单号或位置）、本地面板范围/连接/时钟仍有效、新修订具备有效首尾帧，且真实 Host 的 decoded 与其 speech 使用同一修订、相邻诊断 seq，才允许没有指针时显示排除或取消。该分支不调探测 API。终止、复位或过期不能复用其关联。过于保守的代价是同一合法语句间夹杂无关 Timeline 事件也会压掉提示，不能误标成功。

这里没有新的安全授权：Host 的明确强唤醒终稿才赋予已有 cue；客户端不合成，不替代会话键能证明的已授权入口。公开 Timeline 的 seq 是有界全局诊断计数，revision 被语音控制器在分段结束才分配；不是 onset/partial 修订身份、采集代次或已消费 watermark。局部相邻只说明这一对事件之间没有可见缺口，不能证完整前缀、跨进程复位或通用回执。失败时保留默认错误/重指，不以提示抢救不存在的证据。
