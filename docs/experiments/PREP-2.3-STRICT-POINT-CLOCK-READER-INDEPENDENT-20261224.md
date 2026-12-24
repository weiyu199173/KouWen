# 独立严格 audio PointTurn：实际 Capture 读循环反例（2026-12-24）

与 C [原准备报告](https://github.com/weiyu199173/KouWen/blob/fc582b6cadb8ed3fd4d269ab30902acf119ff372/docs/experiments/PREP-2.3-STRICT-POINT-CLOCK-BOUNDS-20261224.md) 同实现。旧 main `0dd19e86e2773479fc236d21cd62799c11b464f3` / tree `cedbc98c270e57c6af5b64609689f86d8a6e5723` / point_sources `a158111ea73a3e3b71cba172461fbd0fe1d81b5b`；最终 `fc582b6cadb8ed3fd4d269ab30902acf119ff372` / tree `81bb17d3c0d5020e37209757417f3707d208d4be`，point_sources `4abcc49f4120790f859f4ab151e630d13247a923`，C 新专项 `c8b588a0532f6be8c3549b7d0bfbdf3b9b6d58e8`。fc582仅在C c5492d2受测树追加原报告。两树同原 `desktop/voice/mic.py=8b7d6955547d75913e34c3dec013c999f3124bfe`，本轮只有point_sources生产逻辑更改，另4原合成时钟fixture单调修正、测试和文档。未触普通ordered、实际3ffa、真实设备或模型。

云一次恢复，原临时树已失；仅取两公开commit并逐tree/blob验证，同系统 Python/PIL，不新装Locked SDK/ASR或硬件。新增独立 [test_strict_point_audio_clock_independent.py](https://github.com/weiyu199173/KouWen/blob/9a4d2dfd260f4115f55673da3e791173253cd81d/desktop/dsh_visual/test_strict_point_audio_clock_independent.py) blob `5036dc8c6442ab481c11cd0b1fa1363a8c695cfc`，不改测试判词即在两树各跑。用原 Capture/PointFeed/PointTurn、旧仓库 PortAudio 软件替身和固定虚构 PCM，经过真正 `Capture.read_timed`/原点源observer，而不是直接调用anchor以代替读循环。无真人声源、无真实图片/外发或输入。

**旧原实际软件两红，0/2，0.059s**：
- 16k帧声学末端确切等于最新流钟probe，未有严格更晚sample，却已经得到旧PointTurn.last。原不可证明的窄界被误接受。
- 真实读循环内脚本的源时钟 30.00 →30.02→30.019 回退；实际 (available,closed,marks数量,board.port is None,独立capture live) 为 (True,False,2,False,True)，旧observer仍可用。未冒认真实ADC硬件故障。

**最终实际同软件+原新专项10/10 PASS，0.052s**；两独立反例完全同测试复绿，C其他8原专项亦全过（包含旧generic BoardSource等值路线不变、严格前后probe、完整120ms允许与超1ns拒、同值重复不添mark且宿主时序仍严格、停钟在完整断句时不产关联、真实软件16k末端待后probe、48k FIR历史支持、44.1k仅普通timed不许可point）。回退后 exact PointTurn permanently unavailable/closed、marks0、port detached，晚probe不能复活。独立 Capture仍实际软件live直到原owner清理，**不把point退休冒称实体麦已释放**。旧既有96回归的C结果另记，B不重复。

复跑：
```sh
# 原旧树仅加入独立测试文件：应保留两红，不用于正式功能通过
python -B -m unittest desktop.dsh_visual.test_strict_point_audio_clock_independent -v
# revised exact tree加入同一测试文件
python -B -m unittest desktop.dsh_visual.test_strict_point_audio_clock desktop.dsh_visual.test_strict_point_audio_clock_independent -v
```

实际用户本人此前44.1k timed arm拒的原因仍未知，真实点源与原真实窗口的跨模态时钟未验证，2.3及整条实际电脑操控路径不签收。没有改变系统采样率、上一真实用户首次测试或用户机。
