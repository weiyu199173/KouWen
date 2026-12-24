# 独立复验：原语段快照与普通 DeepSeek ASR 替身（2026-12-25）

只用专用云公开精确源码、脚本 PCM/PortAudio 替身、内存 multipart、虚构 SQLite/127 TLS。无真用户设备/资料/API/SDK/图/输入。初始候选 A `08d88547a3568ec7a04808ec69be6a9bf08a85f1`/tree4a277e81c743e651dae45342655177d7e60a4806（本机d79eaa17fb7895c91182c7649cc9c041ea63cc36同树）；C `677741f5bb589622cc3e9d25aea7eec85e5f8531`/treee3a6ba5ddfdc91c4666413ba76367ca4d049ce4e（本机26ca3357bc28441c234d1223d29951ea09e07b05同树）。精确clean源码：

- A ordinary_asr.py=9292293a72cb3b3925b9c4ca8a0f5fb6b1cbc4c6，test_ordinary_asr.py=a16259d6258d305b2ae095828c5462be0b6f431b，test_ordinary_asr_host.py=836cef817997920fc56633e911a348b62b432c21。
- C continuous.py=8f01b38265ce2a61fb68aa4b768caac5ced59ead，ordered_audio_fixture.py=b64e8498bb914d83130d7266287c8610504607d9，test_ordered_utterance_fixture.py=cb310340b43702047f3dd7e44800bd5d58c3e80f，原专项档004b8181dc6d3f4eb688143b49e1d1e0cb0a46e1。

在对应精确树分别执行（不启GUI，不自动搜公开ASR资源）：
```
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.voice.test_ordered_utterance_fixture -v
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.assistant.test_ordinary_asr desktop.qa.test_ordinary_asr_host -v
```

C **5/5，1.370s**；A **14/14，0.212s**；同次shell exit0、0skip。C三采样率实际原Capture和decoder替身关前后独立对照原裁尾的完整PCM/时间范围，prefix独立字节是final真实前缀，final替换旧prefix/current，旧epoch/错票/已说到一半/过长和弱wake拒；bound epoch 后新awake完整段只生成snapshot、不同时本地ASR回执。A真实生成/假接收 multipart 16k mono WAV 头+完整PCM，prefix与final完整累计而非原生流；每请求向上进秒，attempt先保守扣额，最多4次/3个活动、一批最多一次可选prefix，保最大final空间；旧/重复ID、错误JSON、伪票、disconnect、超限、前缀晚到、未知不重发。真实原Host/SQLite/127 TLS一场使用可信合成 receipt+本地complete marks 显式交原 on_final 才实际1次假模型，无Scope/输入/真SDK。不是 C→A→Host 同一个真实语段已联通。

## 独立额外红：绑定同一已awake epoch时旧本地decoder仍可能在途

精确 C 677741f5 上实际脚本替身复现，0.026s，**1FAIL**（不计前5/14），输出固定聚合：
```
{'boundWhileOldLocalDecodeHeld': True, 'oldLocalFinalAfterBinding': 1,
 'snapshotForThatOldUtterance': False, 'realDevice': False}
AssertionError: 1 != 0 : exclusive bound epoch may emit late previously local decode
```
没有同ordinal两份，本机无真实副作用；但新独占绑定没有阻止**绑定前已进入本地decoder的旧完整语段**晚到回调。若用户切模式，不得将新绑定误作旧local final已退休。现独立组合首验必须真实强wake或可信手势之后、首awake发言之前绑定，后续若要支持别时切换，拒绝存在本地在途完整段或先原子退休旧epoch；不要杀已受理旧任务或让其自动重发。C/A/root已获独立红。原脚本核心（使用实际仓库Driver/ContinuousSpeechSource；同精确树 `python3 -B -`）：

```python
import threading, unittest
from desktop.voice.continuous import ContinuousSpeechSource
from desktop.voice.controller import FOLLOW_SILENT_END
from desktop.voice.test_continuous import Driver, wait
class LateLocal(unittest.TestCase):
    def test_held_before_exclusive_binding(self):
        d=Driver(self,ordered=True); opened=[]; finals=[]
        entered=threading.Event(); free=threading.Event()
        def decode(pcm):
            entered.set(); self.assertTrue(free.wait(2)); return "虚构旧本地结果"
        s=ContinuousSpeechSource(decode=decode,
            on_open=lambda *_:opened.append(True) or True,
            on_onset=lambda *_:True,on_final=lambda *a:finals.append(a) or True,
            on_retire=lambda *_:None,read_mode="ordered_pcm",chat_only=True,diagnostics=True)
        self.addCleanup(lambda:(free.set(),s.stop(),s.join(3)))
        token=s.start(authorized=True)
        self.assertTrue(wait(lambda:bool(opened))); self.assertTrue(s.attend(token))
        for _ in range(FOLLOW_SILENT_END): d.push(d.frame(0))
        self.assertTrue(wait(lambda:not s.diagnostic_view()["gatePending"]))
        for v in [0]*8+[3400]*12+[0]*(FOLLOW_SILENT_END+3): d.push(d.frame(v))
        self.assertTrue(entered.wait(1)); owner=object()
        lane=s.open_fixture_utterances(token,owner,s._deadline,fixture_only=True)
        self.assertIsNotNone(lane)
        free.set(); self.assertTrue(wait(lambda:bool(finals)))
        print(dict(boundWhileOldLocalDecodeHeld=True,oldLocalFinalAfterBinding=len(finals),
                   snapshotForThatOldUtterance=lane.take_snapshot(owner) is not None,
                   realDevice=False))
        self.assertEqual(len(finals),0,"exclusive bound epoch may emit late previously local decode")
unittest.main(verbosity=2)
```
上面为保全**旧红**实际断言，不作为修后正例：若实现选择在已有旧local活动时拒绝新绑定，则旧本地回执按原路径仅一次、无新lane是正确；若明确退休旧epoch后才绑定，则迟到旧回执不得交Host。实际caller必须在同一原owner下核该门。同C与A的整合候选另测 exact source-selected immutable bytes、packet first/last（FIR support mark另计）、同原Host的唯一完成语段；前次frame 7与neutral13不叠加，真实API/实体语音/物理pre-wake ADC证据仍未验。
