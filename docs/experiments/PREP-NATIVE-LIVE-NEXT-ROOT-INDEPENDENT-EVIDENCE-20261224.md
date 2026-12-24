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
