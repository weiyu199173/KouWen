# 原语段快照切换与联合普通 ASR：独立绿/红保全（2026-12-25）

续 [初次快照/普通ASR独审](PREP-ORDINARY-ASR-SNAPSHOT-INDEPENDENT-20261225.md)。仅公共源码、云端PortAudio脚本、虚构SQLite/127 TLS与内存假ASR，0真实外部API、设备、用户语音、屏幕、键盘或真SDK。并行工程中的**联合候选尚不签绿**。

## C snapshot exclusive switch 旧红已闭

远端 C `9fe1491526530455e6cea4651ae7a3c75cf31053/tree3e36a66aef622c5fc38bfa84cda796e97e80717c`，本机17633315814e257beb459b17f9ab9c453d76eddc同树，clean。生产 continuous.py 93a3e5bf6890389c82c86c6777001c41e55a9c23、test_ordered_utterance_fixture.py 63a2d0fecae4ae98712a18d8bd1ae7f759b06d06。
- 旧同epoch held decoder 实际独立红（见初档）按**同原PCM及Event hold**修后新正确断言：本地旧活动未结束时拒snapshot binding，旧回执通过原路完成一次；同旧epoch结束后仍不能绑定；明确新attention epoch之后只一真实新完成快照、无第二本地decode，实际释放known。1/1 .032s。固定结果 `{boundWhileOldLocalDecodeHeld:false,oldLocalFinalBeforeSuccessfulNewEpochBind:1,newEpochCompleteSnapshot:1,extraLocalDecode:0,releaseKnown:true}`。
- 另确切C新增 `UtteranceFixtureTests.test_inflight_old_local_decode_cannot_switch_even_after_new_attention_epoch` 与 `test_only_strong_actual_standby_signal_opens_snapshot_and_no_awake_decode`，实际2/2 .075s。整体exit0，0skip。源flag含从真实本地awake工作出队到on_final完成的生命周期；两次bind前均要求首awake onset前，强wake已完成的standby worker不误伤。仅fake snapshot gate，旧frame lane/unbound local未扩大。

## A初版joint正例通过，实际撤回gap红（不得把两个正例叫整体通过）

本机A immutable `886cbbcd10d690c06e3ca818bf968c198d2741ce/tree4da77c425e2b0734042b36d20acaf5739cfe0f28`，clean，尚待最终新远端修复。关键blob：
ordinary_asr.py 2798abb24b136589523249b771a8a830b536b2c1、test_ordinary_asr.py 375c5ede7856823acf2aa2c63b20a8757df11082、ordinary_source_fixture.py 6d0337a751f901422425467fab0a86ee06a44691、test_ordinary_source_fixture.py 95aa9b56d5269546c4c94ec197a697157b23fa7a；
C continuous/test同上述最终blob，lane同已核b64e8498。
真实接缝 initial 两场 `NativeOrdinarySource.test_original_fir_snapshot_prefix_final_exact_wav_to_same_host` 与 `test_new_real_onset_vetoes_held_old_complete_reply` 随本轮 `unittest.main` 导入类自动发现分别通过。前者原44.1k/FIR→实际prefix/full source PCM→内存真WAV→原Host，partial及终态candidate均不直接触发，显式deliver后假模型1、0Search；后者实际新onset后旧ASR收件只计attempt/validated、不交Host，新完整目标仅一次。**同次还发现独立撤回负例实际FAIL，整体3项2pass1fail 1.655s，exit1。** 未单独运行该树新增range/deadline 2；因红先交修，不重复整套。

实际反例顺序：原Capture完整段→C immutable snapshot→假WAV/ASR成功→在原 `batch.candidate_current` *实际返回真*之后暂停；并发调用 `bridge.revoke`，确证其已设置 `retired` 且 `ingressRetireKnown=true`（不是等待未发生的意图），然后释放 delivery。原source/Host并未整体关闭，lane已退但原source.current仍有活ordinal。观察：
```
{'knownFixtureRevoke': [True], 'deliveredAfterRevocation': [True],
 'fakeModelCalls': 1, 'boundTurns': 1, 'realDevice': False, 'realProvider': False}
AssertionError: [True] != [False]
```
fixture-only撤回在未受理原Host task的窗口已确认，仍真实使假接收1次/原Host受理1轮。不能凭 `OrdinarySourceFixture._guard` 在delivery期间持有而声明安全：revoke先batch/lane retire再等该guard，原`session.on_final`、随后source_current没有这条fixture veto。应在原Session exact same turn/receipt的最终接纳与admission门同时可见本地单向veto（或等价明确线性化事务），不改变真实路径、原全权Stop/关麦与其他任务；只重复最后一个candidate检查不封窗口。未知仍不退款/重发，不因修复添加实际权限。A/C/root均已收到。

复验脚本核心（在精确树运行，`PYTHONDONTWRITEBYTECODE=1 python3 -B -`；原独立试验因导入NativeOrdinarySource类被unittest自动发现，另2正例实跑）：

```python
from threading import Thread,Event
from unittest import TestCase,main
from unittest.mock import patch
from desktop.qa.test_ordinary_source_fixture import NativeOrdinarySource
from desktop.assistant.test_ordinary_asr import inspect,reply
from desktop.voice.controller import FOLLOW_SILENT_END
from desktop.voice.test_continuous import wait
class BridgeRevokeFence(TestCase):
    make=NativeOrdinarySource.make;frames=NativeOrdinarySource.frames;bind=NativeOrdinarySource.bind
    def test_revoke_after_final_candidate_check_before_host_accept(self):
        def receiver(request):
            return reply("fixture",len(inspect(request))//960,"写一个日落短剧")
        self.make(receiver,rate=16000); b=self.bind(False)
        self.frames([0]*8+[3400]*12+[0]*(FOLLOW_SILENT_END+2))
        self.assertTrue(wait(b.poll_snapshot)); self.assertTrue(b._latest.complete)
        self.assertIsNone(b.run_one()); self.assertEqual(self.srv.model_calls,[])
        checked,release=Event(),Event(); delivery=[]; revoked=[]
        real=b._batch.candidate_current
        def held(owner,candidate):
            result=real(owner,candidate)
            if result: checked.set(); self.assertTrue(release.wait(2))
            return result
        with patch.object(b._batch,"candidate_current",side_effect=held):
            t=Thread(target=lambda:delivery.append(b.deliver_final()),daemon=True); t.start()
            try:
                self.assertTrue(checked.wait(1))
                r=Thread(target=lambda:revoked.append(b.revoke()),daemon=True);r.start()
                self.assertTrue(wait(lambda:b.report()["retired"] and b.report()["ingressRetireKnown"] is True))
            finally:release.set();t.join(2);r.join(2)
        self.assertFalse(t.is_alive());self.assertFalse(r.is_alive())
        observed=wait(lambda:bool(self.srv.model_calls),seconds=.5)
        print(dict(knownFixtureRevoke=revoked,deliveredAfterRevocation=delivery,
                   fakeModelCalls=len(self.srv.model_calls),boundTurns=self.access.report()["bound_turns"],
                   realDevice=False,realProvider=False))
        self.assertEqual(delivery,[False]);self.assertFalse(observed)
        self.assertEqual(self.access.report()["bound_turns"],0)
main(verbosity=2)
```

修后保相同负例期望、真实旧onset与prefix/full正例、原packet span/absolute deadline定点回归。不能把模型替身/原软件内存桥当实际用户端可用性，也不能因为新旧源修复开启真ASR。

## 联合撤回修后实际独立结论（最终精确远端）

A最终 `2d6cf0aa11e2bbcfca1e3f407d61537cf5218535` / tree `865e9b04fbc78efa952be2b4a22ec00be72a2342`，云本机同树 `9aaf68db0eff12f3eda8b0988d2e6a133df32b93` clean。8关键生产/测试blob逐个从远端精确commit读回匹配本机：continuous_voice.py f3d410567865c2d3a8e61f5fe31b33adfc4a943c、ordinary_source_fixture.py 67dcad76126f155651d61875670e2c47b7ec457f、test_ordinary_source_fixture.py 8298c53f517ad43b6d2afaf74f0836e7c64ca434；ordinary_asr.py 2798abb24b136589523249b771a8a830b536b2c1、test_ordinary_asr.py 375c5ede7856823acf2aa2c63b20a8757df11082；C continuous.py 93a3e5bf6890389c82c86c6777001c41e55a9c23、test_ordered_utterance_fixture.py 63a2d0fecae4ae98712a18d8bd1ae7f759b06d06、ordered_audio_fixture.py b64e8498bb914d83130d7266287c8610504607d9。

- **原独立撤回红同一脚本正向断言不改**，仅将导入 test class 改成module alias，避免 unittest 额外自动发现。实际1/1 .705s：`knownFixtureRevoke=[True],deliveredAfterRevocation=[False],fakeModelCalls=0,boundTurns=0,realDevice=False,realProvider=False`。同一个candidate_check已真/暂停、原bridge已实际retired且ingress known、再释放的同步点；非改时序“测试通过”。
- 实际6/6 2.212s，完整shell exit0、0skip，定向命令（均在上述精确树）：
```
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \\
 desktop.qa.test_ordinary_source_fixture.NativeOrdinarySource.test_original_fir_snapshot_prefix_final_exact_wav_to_same_host \\
 desktop.qa.test_ordinary_source_fixture.NativeOrdinarySource.test_new_real_onset_vetoes_held_old_complete_reply \\
 desktop.qa.test_ordinary_source_fixture.NativeOrdinarySource.test_revoke_after_local_final_queued_before_original_task_admission \\
 desktop.qa.test_ordinary_source_fixture.NativeOrdinarySource.test_original_capture_withdrawal_before_receipt_delivery \\
 desktop.assistant.test_ordinary_asr.OrdinaryFixtureTest.test_exact_packet_range_matches_actual_pcm \\
 desktop.assistant.test_ordinary_asr.OrdinaryFixtureTest.test_expiry_observed_while_checking_actual_snapshot -v
```
  实际原44.1k/FIR成段1prefix+1final两个精确WAV，暂稿/未交付final零DSH、唯一明确原Host task最终1个本机假模型收件；另实际16k新onset使旧持有请求仅计attempt/validated且不发布，新目标独一次；两完成正例0 Search/Scope/实际设备。已局部队列accepted但真正Host mutex阻admission时发撤回，原回执实际失效，0 bound/0 fake Model；从原Host关麦实际释放source，迟到收件拒。异常PCM包范围及trusted callback期间到期均0假wire。
- 最终源码确切：原 `ContinuousFixtureSession.on_final` 共用 `_accept_final`，只新增内部 `_on_ordinary_fixture_final` 且私管loopback/natural fake-only/ordered/current/no platform/绝对期限；`_Turn.fixture_veto/fixture_deadline` 绑定原turn内存事实，原 `_valid_locked/_live/voice_current` 三段沿用、先set再清本地ASR/lane。普通原来源/真实服务默认路径无该额外字段，已入队但撤回的fixture turn在真正admission前被识别为incomplete而不冒结果。原C epoch fence仍 byte-exact。范围检查直接核PCM帧数=packet span，慢的可信见证后复核绝对deadline；不是拿FIR support mark作pcm长度，也不把普通callback ordering当物理ADC时钟。

**本轮独立7/7，C上一轮定向3/3；不将重跑叠加进A全矩阵（A报告57项47过10现有SDK资源skip）或C旧5/7。** 以上是完整原软件受控纵切而非真实云服务、真实物理麦、真实模型/SDK、跨设备、真实低延迟或费用验证。原有真API/屏幕/操作权限未开启；将真实服务的连接/HTTP未知、计费、物理pre-wake、实际可见性与取消后的真实外部效果证据留下一轮另行签核。不能将fake请求attempt/validated等同真实供应商计费或实际远端已清退；若已经实际提交外部业务的未知回执不能自动重试。此独立绿仅支持当前受控fixture合入评审。
