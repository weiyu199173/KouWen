# 自然语音 unknown Stop：原单根继任与原多根自动二撤的独立实证

独立 gate，不改生产路径，不是真实用户/模型事件。不把此前真人 3ffa 首验未
完成推断成以下这些确定性软件反例。冻结的 prebind 候选
`3ac5cb247f7c64c1e85d79367c5afd147a005d08` /
tree `30099a3aa67c01f7f4a7e8bd1077e157240201dd`，本机等树 c090cd7。
原生产 blob：continuous_voice 08f7cec4303c7fe09ed738ebf1bdea52abe8bb11；
dsh cec28bb42082875324a28f18deec003b239e432e；
natural_dsh 094e2061e97ec1f5cd3bbd42bccdfd61e62430da；
host 5c4c0e30365e7b79cd5f07c8a8b8b859a9cc5ec7。

实际回归原 Host、原 SQLite 本机任务、受信合成有序声源事件、真实
NaturalDshAccess/DshGateway/PublicSearchRelay 逻辑；实际 socket 硬禁，
仅合成 HTTPS transport 与 private SDK pipe 替身，真实模型/设备/用户档案 0。
独立脚本 `desktop/assistant/test_natural_unknown_stop_independent.py`，
commit f17ec20a0773773ae425f74cb5f05337d4359d84，
blob 770a5ba5332a2afe8b2beda0f2aed4ca1ce17d80。与旧冻结树分别保存。
一开始两场按指定 exact 本机提交实际复现；B 随后修改未提交 worktree
期间第三次组合执行得到 3 绿，**不是 exact 证据**，不计。
最终从 `git archive c090cd7…` 独立不可变公开源副本复跑，四生产 blob逐字
核对及同原执行脚本，1.228 s，三项 **1/3（两项真实红）**：

- 正常单根：裸唤醒、无完整目标、回待命均不消费，随后一条完整语音已接纳
  同步本机预绑定 1。已证 Stop 后原 source 仍监听待命，任务已撤，
  bound 1，Messages 尝试 0。正常 Stop 不是关闭语音授权。
- 单根 unknown Stop：故障注入仅原当前共享 `delegation.revoke=False`，
  原 Stop 返回 False、当地状态 stop_unconfirmed；但源仍监听。随后
  可信新唤醒/完整句竟然让原 Host 同 root rev2 接纳，同一个真实 relay
  通过假 Messages 一次尝试/一次验证、原 `dsh_text_reply`。
  accepted 2、bound 2、asks [1,2]；因此 unknown 后续产生一项实际本地
  模型路径行为，不是只显示错误。真实外发 0。
- 多根 unknown Stop：注入真实本地撤销**首次**返回 False，若之后被调用
  则原真实本机 SQLite revoke。原动作 ACK=False，但 source worker 的
  清退 `_stop_owned` 自动再次撤销；实际 revokeCalls=2，
  phase=done，原 taskRetained=false，accepted1/bound1/Messages0。
  本地未知被非本人明确的第二次撤销改写为成功。未声称取消远端操作。

必须未知 Stop 阻断相关自然语音本次授权/所有新承接，已消费位置不退。
退源不能再次自动提交同一尚未核实的共享 Stop，保原 Host 同 root/revision
未知事实供本人核对、主动明确重试；正常已确认 Stop 保原待命，
不能误撤独立任务。此 gate 仅描述当前真软件缺陷，不扩大权限或另造调度，
实际 B 精确修复后原三断言再核，尤其自然单根/多根的同源与原任务身份。

## 最终独立复验通过（真实软件边界，不是真人再试）

B 最终远端 `8a84e4e81929babf4e7ffb3a472ab5e26ecd81b2` /
tree `2958a4b90111bbaf32cabd45781493e0744e77ac` 与实际本机不可变
`e04f4d056a5792c18b418ce27b5a55652abd0a2d` 完全同树。独立 `git archive`
后逐 blob 核对：continuous_voice 963612b88d641059a8d35498f5cd0032e86fb145；
dsh cec28bb42082875324a28f18deec003b239e432e；natural_dsh
c30758ad108d3e7f4714e3e3a26d1fc9b10e1855；host
0fee8e197376458b9c0e4df8adbd6bd9d3e76372；原 B 预绑定/未知契约测试
911ae2f4f1dc8a52fab7c3e70c6d9a7bd26bba70。

A 定向 **9/9**，均原实际 Host/SQLite、受信合成源、原能力与 mock transport，
不安装/启动真实 SDK、模型、用户设备或网络。原 3 项脚本 f17ec20 原样
3/3（1.094s）：未知单根实际 source retired、revision1 保留、accepted1 / bound1、
Messages 尝试与验证0、asks [1]，不再任何续发；未知多根仅一次共享 revoke、
phase error、原任务保留，accepted1/bound1/0wire；原已知 Stop 仍保同源待命、
裸唤醒0消费、真实完整目标才消费1/0wire。原未知 Stop 后本人显式同任务重新
核对/Stop 的实际成功仍使共享撤销确认，不是原失败回执自动变成功。

新增 whole Host teardown 同样不可把旧未知自动二撤，正常真正活跃任务
退出确实撤一次，2/2（0.056s）。独立第二脚本
`desktop/assistant/test_natural_unknown_stop_exit_independent.py`，commit
8b97ec90b6af7b47461949e83e184bf4ffc466ae，blob
53cd2844af720bd683eda123673e12d7b6675b04。
再定向四项：B 原 single/multi prebind 间隙真实 Host 修订到 rev3、最终文字
且第四拒绝，以及原已明确多根 known/unknown Stop 同一源语义，4/4（0.475s）。

复现：从上述 B 精确提交导出公开代码，将本独立分支两测试原文件用于同一
Python 导入环境（不使用任何用户档案），运行：

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v \
  desktop.assistant.test_natural_unknown_stop_independent \
  desktop.assistant.test_natural_unknown_stop_exit_independent \
  desktop.assistant.test_natural_host_prebind_gap_independent.HostPreBindGap.test_single_root_prebind_gap \
  desktop.assistant.test_natural_host_prebind_gap_independent.HostPreBindGap.test_explicit_multi_root_same_root_prebind_gap \
  desktop.qa.test_native_live_multi_root.HostContract.test_unconfirmed_stop_even_with_standby_true_retires_source_and_rejects_followup \
  desktop.qa.test_native_live_multi_root.HostContract.test_explicit_multi_root_stop_then_fresh_wake_and_completion_share_single_source
```

现两真红在不修改旧断言下均转绿，未知不继续任务、无源自动追加撤销，正常
Stop、正常退出与原完整接受点计数仍可区分。没有跨项目、真实外部效果、实际
权限扩大；实际真人沟通/当前模型服务可用性、完整真实电脑操作仍须另验。
