# 第一核心 G02/G06：共享窗失效，旧参考图不能重画

开发基线：远程独立候选 `1dedc5e45e93f4cf85e54e44cb1da77864826976`；核对时的远程 main：
`9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。选集成候选为基线以保留 G01 的语音
撤下及 G02 时间区间检查；本补丁未改 main。

## 修改和接入

真实观察页 `desktop/pet/web/timeline.js` 原来在下一次视频帧等事件才察觉来源失效：
输出旧图的 `createImageBitmap` 已经排队时，没有新帧就没有新的代次。回归先用该基线
复现了先改尺寸、再完成旧解码，观察页错误画出 A。新检查接在现有视频取样、指针、
声画对齐、位图绘制/失败和本机时间轴轮询入口。观察重新发现原始尺寸变化，或收到
排队的 video resize 通知时，都撤下共享图、指针和语音参考，并推进该媒体会话的几何代次；
同一已经显式选择的轨可采 B，但只有新帧、新指针、新语句才有 B 标记。失效、暂停提供
内容或非窗口的视频轨不再提供参考图，清理用既有停止路径，必须人工重新开启。旧回调只能
关闭自己的位图；重复 A 语音终态不能撤掉 B。独立的订单布局证据、原生候选、Host 计划、
用户授权、人工停止和执行路径无新增能力或更改。共享图仍不上传，用于观察页的只读提示。

边界依据：[HTML video 尺寸](https://html.spec.whatwg.org/multipage/media.html#dom-video-videowidth)、
[MediaStreamTrack 生命周期](https://www.w3.org/TR/mediacapture-streams/#life-cycle)。

## 复现与结果

```sh
node --test desktop/pet/tests/test_timeline_resize_decode.cjs
PYTHONDONTWRITEBYTECODE=1 python3 -m desktop.pet.tests.check_timeline_drawn_frame
```

第一条 8/8，第二条真实回环 Host 与生产 JS 基于定时 DOM、Canvas、媒体轨和解码替身；
能无歧义注入没有下一帧、resize 通知晚到、A 解码成功/失败，以及轨 ended、disabled 或
不再是窗口。另一个同 Host 场景送入时间固定的合成 PCM16（480 个样本/块），使用实际
VoiceController/VAD、固定词替身和现有 typed 语音事件输出。A 晚画 0 次，B 新手势确认后
正常显示只读指向，人工停止清除；该 PCM 场景 5 次时间轴 GET、0 次执行。竞态组 15 次 GET。另跑订单遮挡回环测试、
 Node 52/52 和 Python 40 项（38 通过，2 缺语音模型/语料而跳过）。测试不扮演真实
麦克风、图形系统、浏览器屏幕选择器，也不代表模型理解或跨应用验收。

未量化真人时延：图声时钟为夹具可控值，浏览器真实 resize 事件顺序、后台轮询节流、
原生窗口遮挡和同尺寸来源身份仍待验。下一步在普通权限目标系统用两扇同标题自有窗，
开窗口共享后改尺寸、失焦、停轨及重新授权，核对浏览器可见结果和真实回退。
