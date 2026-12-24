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
