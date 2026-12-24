# 4.3 准备：同一有限实际语音批次跨根（独立验收合同，待候选）

2026-12-24，基线 [3dfbb3c](https://github.com/weiyu199173/KouWen/tree/3dfbb3c0a395773975ad454e60cc1ab07cfa43f2)；现本人机待首次实际体验的 **3ffa6594834a3d03839eb7a76a20faacca7cafad 不换、不升级**，它是明确单根的有限真实批次。此前只有 [f1f3701](https://github.com/weiyu199173/KouWen/blob/f1f3701995ed21cb4642a8fcce99822c41545c21/desktop/qa/test_native_natural_next_root.py) 等原Host/锁版DSH/合成本地TLS、受信合成语音marks的多根实证，**不等于真实模型、声学、用户授权或设备实证**。本档仅拟检验独立新候选；未开真实服务、麦克风、用户机、窗口，未修改生产代码。

## 锁定真实入口与旧证据

- `desktop/assistant/natural_dsh.py` fbacc3b6 与 `public_search_wire.py` f4e765fe 的构造条件两层均拒无fixture的 allow_new_roots；单独 confirmed=True不扩大此限。
- `desktop/qa/native_continuous_dsh.py` 23bff837 的现 `--confirmed-live-preview` 掩码对话明确本批仅同一委托、含改口最多3完整用户轮、6次Messages、3次Search尝试，且Stop后不接新委托；Key本机内存、不印密钥；无实际设备、原音/屏/文件外发和任意URL。此旧有限授权绝不能被后续代码/配置解释为允许多根。
- f1f3701所验包括 A完成→同scope/source待命→实际合成KWS→不同root rev1→在途改口same root rev2（5M/2S）；Stop后新root及旧Search迟到拒（3M/1S）；另独立owner、SQLite predecessor CAS、完成回执与真正standby之间的onset竞争。仅前述范围保留，不复跑旧全部。原source新根只能fresh acoustic on_wake的可信决策，备用click只注意力不提供新根权；本轮真实用户仍需另一次明确批准。

## 定向检查（最终源码冻结后）

| 检查 | 必须观察到的行为 |
|---|---|
| 单根原入口／新选择 | 原单根保留。另一个显式新批次选项与**本人明确同意的新范围**，不得默认、不可从旧confirmed布尔/CLI单独/HTML字段/模型/重启解释成授权。取消、无密钥、check-assets均零key流/麦/真实API；确认窗清楚说明同授权可以跨新根、总时间及额度不续。不采集密钥值。 |
| 同一源新根 | 实际完成回执已接受且原source standby真实成功，或者原任务Stop确认、旧执行已封闭并真实回待命；仅当同source和权限在有效期内经一次fresh acoustic wake与完整语段，才进入不同task ID、rev1，新根不混旧goal/response。无目标的唤醒超时回待命不计任务轮；备用attention/弱命中的语义不足、重放旧wake/marks、未完成语段不能兑换新根。旧任务历史仍真实固定终态，不能改成新任务/伪Stop。 |
| 在途改口 | 尚在当前活动任务，包括模型终态已到但真实standby CAS未提交，新真实onset先veto旧轮，再明确完整语段才形成同根 rev+1；不因任务沉默或临时无声音而新开根/续发，旧任务不可自动恢复。 |
| 局部Stop与整批撤权 | 精确当前root/rev Stop只该任务，保待命和原有限范围；旧root Stop不得撤新根。未知共享撤销、source standby False/异常、worker group未知均不能产生继任wire；不可把本机撤回声称远端已清退。关闭麦或自身窗口失联撤整份授权及source epoch，旧wake/proof/slot/token永久失效，不复用旧批次。 |
| 旧票、当前性、范围 | 独立验证A已送Search或最后模型回执在途、新revision/new root后A迟到不能显示/污染B；旧requestID/token/goal/owner/project/profile/inode/source/current/expired/伪successor proof拒。跨Host数据库CAS不得抢独立任务。新root前旧group退出未知不得实际spawn/admit/发wire，出现本机未核实状态如实显示，不盲发。 |
| 总量与失败 | 全批共最多3个接受的完整模型委托、总6M/3S、每轮2M1S、1024/off及实际原公开Search权限。不因为进入新root/失败/Stop/无回执退额度。用真实原锁SDK和私有TLS替身，在必要场景让三轮都用2M1S核最大值、第四轮0wire；另已送但失败/取消不重试不重发。自然创作/规划直接答可以零Search，模型自述不作检索或真实操作证明。 |
| 原可见气泡 | 真实root/rev/turn归属原brief/历史列表，旧completed/failed/Stop固定泡不被新根覆盖，最多3、固定不自动淘汰、X仅关闭通知无新命令/请求；不为此复写UI或伪造新状态。 |

**静审待专门验证的既有边界**（不是已复现产品故障）：NaturalDshAccess.bind 的唯一 request_id 在 relay 的实际wire turn还会检查；本机已bind但未到首个wire的ID目前未单独保留，不能用旧ID给新根，宜覆盖全批。绑定预算发生在异步worker的bind，Host已接受而在bind之前撤回/失败的情况不会消绑定计数；若新真实授权口径仍为最多3个完整已接受模型委托，就需同样保守占用该限额（无任务唤醒/静音/Stop不算模型轮）。真实natural DshGateway.ask当前把外层current直接交给_exchange，最终access.complete会拒旧票但independent capability revoke/expiry时外层current仍True的在途进度应单独受同一access约束；同现Team/scope的减法门，不新增工具。Stop的standby回调若抛异常也应永久阻断相应继任资格，不能仅处理False并留旧proof。首个实际API批不替用户换成新模式。

## 实施和证据边界

先与A核新候选确切源码、双层wire gate及旧单根构造边界；若云仍不可执行，保留静审与已冻结实证，不重复装整个SDK、真机/真实服务测试。真实模式构造验证只用无真实值的合成字符串、显式禁网络且不启动实际relay；正向何种同意须在真正新的本人许可后另测。实际模型/Search测试永远另批；本档不授权、不开真实入口、不宣称已取得本人同意或旗舰阶段达标。
