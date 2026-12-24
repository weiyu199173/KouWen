# 独立定向证据：真实语音多根候选（首轮，未签收）

2026-12-24；独立合同 [379d5198](https://github.com/weiyu199173/KouWen/blob/379d5198bd1c8b4fb06bf931f142d8763cae71a8/docs/experiments/PREP-NATIVE-LIVE-NEXT-ROOT-INDEPENDENT-CONTRACT-20261224.md)。旧3ffa实际用户首验不更换，不取得本人新模式许可。本轮A本机精确源码 **b18d68f6e818e47f4402b8e9a859400135da55bb / tree acf5b83d1c7b40e02dce6c39d6ec2c67febdd19b**（等待公开远端同blob）。A证据新11/11（原Host、可信合成语音源、mock官方transport；无SDK实际运行）、旧组合43/57（14锁SDK缺依赖跳过）。独立只读核树后不再安装/运行真端。

## 实际独立定向

1. 系统云原checkout准确HEAD/tree且工作树干净，七变更文件与冻结一致。下列五项实际 **5/5 PASS 0.062秒**：
```
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS python3 -B -m unittest \
 desktop.qa.test_native_live_multi_root.Contract.test_real_requires_both_explicit_confirmations_and_fixture_cannot_claim_them \
 desktop.qa.test_native_live_multi_root.Contract.test_native_masked_dialog_requires_extra_choice_and_cli_modes_conflict \
 desktop.qa.test_native_live_multi_root.Contract.test_real_mode_fixed_wire_shared_three_root_budget_no_old_credentials_or_context \
 desktop.qa.test_native_live_multi_root.Contract.test_bound_without_wire_request_identity_never_reused_and_late_terminal_denied \
 desktop.qa.test_native_live_multi_root.Contract.test_unknown_real_mode_transport_spends_attempt_and_never_retries -v
```
确认新真 multi_root 两个显式同意条件与另外模式、旧单根默认 false、mock GTK 未勾/取消不读虚构key值；真实模式固定官方 host 的 **Mock transport** 三根共有6M/3S九次请求尝试、第四拒、旧token无效、未wire旧request ID亦不能重复，合成未知发送消1尝试不重发。测试禁 socket.socket/真实HTTPS，仅使用虚构值和动态合成内容。未使用真实API或锁SDK、没有实体麦/窗/个人数据。

2. 独立选四项 `HostContract.test_host_accepts_three_then_rejects_fourth_even_before_any_wire_bind`、`test_unconfirmed_previous_worker_group_blocks_new_spawn_and_admission`、`test_explicit_multi_root_stop_then_fresh_wake_and_completion_share_single_source`、`test_host_final_capability_revoked_after_gateway_complete_is_not_published` 一轮实际尝试：**0进入产品**，均在 TemporaryDirectory setUp 因只读云无可用临时目录 ERROR，0.009秒。此是环境阻塞非产品红，也不计入独立通过，不绕拒。保留A已保存的Host实际mock证据；静读本候选新增原Host accepted-turn 计数（即使worker未bind）与Access独立current/terminal复核、原group未知禁spawn/admit路径，以及真实继任的同址source/旧token范围。

## 新独立真实软件反例：关批并非原子

首b18 的 `NaturalDshAccess.__exit__` 先调用 `revoke()`（其内部锁会释放），下一语句才在新的锁区置 `_closed=True`。以实际类与锁、确定性线程调度，仅在原 revoke 返回后人为hold，证明这间隙可发出继任本地grant，不是远端已发送实证。具体复现（系统 Python，无任何socket、真实HTTPS、实际模型、SSO、用户输入）：
```python
from threading import Event, Thread
from unittest.mock import patch
from desktop.qa.test_native_live_multi_root import explicit, ROOTS, REQS
with patch('socket.socket', side_effect=AssertionError('no sockets')), \
     patch('desktop.assistant.public_search_wire.HTTPSConnection',
           side_effect=AssertionError('no network')) as https:
    a=explicit()
    old=a.bind('第一虚构目标',(ROOTS[0],1),REQS[0],lambda:True)
    assert a.admit(old)
    revoked,resume=Event(),Event()
    orig=a.revoke
    def controlled_revoke(*args,**kw):
        orig(*args,**kw);revoked.set();assert resume.wait(2)
    with patch.object(a,'revoke',side_effect=controlled_revoke):
        th=Thread(target=a.__exit__,args=(None,None,None));th.start()
        try:
            assert revoked.wait(2)
            proof=a.seal_root((ROOTS[0],1))
            admitted=False
            if proof is not None:
                new=a.bind('第二虚构目标',(ROOTS[1],1),REQS[1],
                           lambda:True,successor=proof)
                admitted=a.admit(new)
            print(dict(close_entered=True, local_revoked=old.revoked,
                       new_proof_minted=proof is not None,
                       new_grant_admitted_before_closed=admitted,
                       wire_attempted=a.report()['messages_attempted'],
                       real_network=https.call_count))
        finally:
            resume.set();th.join(2)
        assert not th.is_alive()
    assert a._closed
    if admitted:assert a.context(new.token) is None
```
实际得到 close_entered=True、local_revoked=True、**new_proof_minted=True、new_grant_admitted_before_closed=True**、wire_attempted=0、real_network=0。线程恢复后整批关闭，token失效。故须在新的真实多根cap同一短锁内先永久关闭并撤active ticket，再锁外退relay，不能在关批开始时仅撤旧票而仍接受继任；不能以未知发送重试或首次单根历史回避。此为本地授权竞态，经主线修后同一反例应从红变拒。

另静审 `ContinuousFixtureSession.task_stopped` 的明确失败态：real_multi 当 confirmed=False 但 source.standby 返回True时，旧_task仍在且_source未退，_next_root=None，后续新wake可能进入普通same-root revision路径。实际原Host共享撤销CAS未核不能称新wire已出现；但这一未知Stop语义应明确fail-closed，不应仅靠新根proof缺失去防旧root复用。已交A最窄定向；未在只读环境伪造另一个Host来宣称实际结果。

未换首次单根入口、未修改main、未连接用户机/真实服务/设备，仍未签收真实跨根用户许可。


## 两个红例修订后的最终独立核验

A最终本机冻结 **510fb13d6312deb4de9e971562e613222a1f202a / tree df14df0c1c10ad47814772c311c73b97354721e0**，其公开候选 **[0855550859add15054752190d524566218567bc1](https://github.com/weiyu199173/KouWen/tree/0855550859add15054752190d524566218567bc1)** 七变更文件逐blob回读同实际本机。新增三blob：
- continuous_voice.py `b6a17c6fef57a309d6457719ba54df8997fcbdbe`
- natural_dsh.py `cabac1df8608e0f1341fc7a6c06d90be92169e5e`
- test_native_live_multi_root.py `71ab7cdddf41246a1fee8f600f3afe7e1794121b`

其它四路径 gateway 5ac85bc01e612f8e6590d6702fb5cf0d97da1266、wire ffc319a4078b052b35b582627f7331a3d1a26846、Host 56856dbaac81c8deefea8384e1fec65f89e5c3b4、launcher ca54bd3a77895989a1c44c8f6b09e3c929411da1 与首测相同。

- A将上两反例保存，修后实际新 **13/13**，包括原Host+受信合成源的未知Stop场，mock官方Transport，非真实锁SDK/真实用户。
- 独立最终仅新增关闭反例定向：
```
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS python3 -B -m unittest \
 desktop.qa.test_native_live_multi_root.Contract.test_close_latches_before_another_root_can_be_sealed_or_admitted -v
```
在先验证510fb13d精确HEAD后 **1/1 PASS 0.012秒**。修后真实multi-root模式进入关闭时，同一短锁设置 _closed、active ticket retired/revoked，清successor，随后锁外等待relay清退；按同一受控延迟清退测试，旧root不能seal，新bind拒，旧token不可用。旧single/fixture模式原语义不改。保留首轮中间继任admit真实本地红，不称其已外发。
- 修后未知Stop静审：real_multi confirmed=False 同session锁调用 _retire_locked('stop_unconfirmed')，清 proof/源 epoch；锁外 _stop_once 后直接退出，**即使 standby 本来可返回True也不能从旧root继续或创建新root**。confirmed Stop原真实standby成功后才封旧根的语义不变。A已经实际合成原Host/SQLite测试；独立前次Host setUp被环境拒，未重复或伪造Host。
- 另按原真实DshGateway对象做过两个**无Host/无SQLite**的局部软件验证（共享代码从首轮到最终此两路径不变，执行时没有单独记录HEAD，不冒充最终整树重新联测）：模拟旧draining group未知、Event已结束，实际Gateway报 Previous worker exit unconfirmed，未调用 spawn/admit，0wire而第二binding保守消耗；另一独立cap.revoke，外current仍True时真实Gateway的新current gate拒绝，Mock旧进度和最终响应均未交还，HTTPS调用0。这两项不代替真实进程组或原Host联测。

## 签收边界

仅同一有限真实模式的本地合同及合成替身实证获独立小步审核；最终两修对上述闭锁反例均有对应证据。真实多根API、真实ASR/KWS、实际用户首轮的新确认仍没有发生；不扩大旧3ffa单根首验。用户只有另行明确同意新模式并亲自勾选新范围、输入掩码Key和开启麦，才可由主控安排真实测试。第一批总量不变、后续真实操作授权仍独立。没有重跑旧锁SDK全套，没有真设备/真实外联/用户数据。
