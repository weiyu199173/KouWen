# 1.8 专项见证：当前修订的图，真正送给了哪个接收器？

本记录只裁决既有工程入口在隔离环境的行为。生产基线 [ff73893](https://github.com/weiyu199173/KouWen/tree/ff73893bb9e3ed62d023c29e481367da966736d6)；修补后的独立候选 [a80771d](https://github.com/weiyu199173/KouWen/tree/a80771d8e712009eea94338c3a3c045912349d79)。本分支只增实验，不改生产代码、签核、权限或端点。以下使用原锁（Git blob `70f0f3ab544ae7f0355858633250fa0a1ca78281`）、DSH 0.3.0-rc.4、云 Linux、Node 24.24.0、Python 3.12.16。接收器均在 127.0.0.1，假凭据、临时档案与人工生成的图；不是正式服务、操作系统桌面、真实模型或键鼠。

## 收件器实际看到了什么

真实的 Python VisualModel、前台线程核对/有效期、私有管道、Node bridge、SDK Loader 与已安装的模型适配器。桌面身份由合成见证提供；有真实的本机委托/修订状态。接收器检查 origin 与路径，仅原回环端口的 `POST /v1/files` 和 `POST /v1/messages`；另有不同端口的接收器记数。Files 确实读取上传的 multipart 文件，随后在内存解码，比对全 32×16 的两半图案，而不是只找 PNG/WebP 文件头。未保存图片/请求/标识值。以下 6/6 在候选通过：

| 情形 | 原接收器实际结果 | 不代表什么 |
|---|---|---|
| R1 黑白图 → 改口 → R2 白黑图 | 每个获准修订恰有 1 Files + 1 Messages；模拟 Files 不可用时，同图内联字节与该次上传相等。R1 在改口后的额外请求被挡，计数没变。R2 只有一条用户消息、一个图；原目标作为已告知的历史字段，只有新目标有效。 | 接收器收到图不代表云模型看懂图或执行完成。 |
| Files 受理 | 实际上传数据是当前白黑图；Messages 只携带该 Files 收件器给出的测试 file_id。 | 不证明正式提供方在收到引用之后如何读取、留存或删除。 |
| Files 返回 307 到备用端 | 备用端 0；原端已经收到 Files，随后又收到 Messages 内联同图。 | **不是零发送**；现有命令明确申请向 Files 和 Messages 发送。以后不能把“同一服务”当作用户只选一个接收动作时也同意两种传输。 |
| Messages 返回 307 到备用端 | Files 已收图；Messages 已收原请求，再拒绝，未产生建议、未自动重派，备用端 0。 | 失败不会抹掉首次上传。 |
| Files 收到图但延迟回应，此时停止 | 1 次 Files 已经到达；本地退出等待，证实直接桥退出，再释放原接收器的回复并观察 0.5 秒。没有后续 Messages，已停止的调用再次尝试也未增加请求。 | 只在该调度与时间窗口见证，绝非撤回远端数据、完整进程树退出或任意时刻绝对停稳。 |
| 当前屏幕见证否决 | 未向任一接收方提出请求，未获模型建议。 | 未调用设备，不是原生平台验收。 |

## 联合复核及旧夹具为什么需要调整

- 旧实验 [078ac5c](https://github.com/weiyu199173/KouWen/tree/078ac5c3e455ed9d2047d13999885ff8290414c7/experiments/p0_joint_gate) 按原样在 ff73893 跑：138 项中 136 过、2 失败。两条旧**正向夹具**直接调用已关联的视觉模型，不带 1.7 明确新增的屏幕拥有者，因此被正确拒绝。新实验只给此前的合成正例补屏幕见证，保留修订/时限的原断言，还单独要求无见证的派发及最后写前检查均为 false。正式的 1.7 入口测试也加入。并不是调整产品门槛让测试过。
- ff73893：更新后联合 156/156，SDK 10/10，双回环图像组 6/6，完整 SDK 可贡献端点对照 3/3。第一次建立图像夹具时错误假定任何图片都会以 WebP 发送；本货样也可保留 PNG。夹具改为解码 PNG/WebP 核对真实像素与内容，而不是把协议碰巧选的编码当要求。
- a80771d：实际重新运行（并非沿用旧成绩）。联合 **157/157，0 跳，40.863 秒**；新增一项来自该提交的工作器即时交接否决。另跑该提交改动所对应的 control.test_target_scope **8/8**。图像组 **6/6，5.838 秒**。通过源文件逐项比较，packages 下文件与 ff73893 一致；仍重新运行 SDK（含 tsc）**10/10** 及贡献资格三组 **3/3**。不把不同集相加为功能完成数。
- SDK 官方启动层加载/组合桌面配置：日志、插件包清单、image-offload 三项禁载；正常目标/系统提示和 user/session 标识头仍在。旧配置普通回环有清单；测试侧让同一回环具备贡献资格时有合成日志、工作目录、OS 和清单；新配置同资格没有这两个扩展字段。每组只发一次 Messages，0 个工具。SDK 超预算合成图 0 次 Files、0 次 Messages、无文字替代建议。运行正式用例也覆盖截断/取消、Files 配额与同端内联；不是已审核所有字段或完整活动插件树。
- 分别用固定上游 [22a53e1](https://github.com/deepseek-ai/deepseek-harness/tree/22a53e17f6b4c38096bfa655da76c46f2f9887b3) 的源函数重跑新旧 overlay：每组 6 个内存 Messages 信封，0 网络。MCP scope 等仍是静态源码见证，不称已安全挂载。

## 复跑与恢复

用新建的候选副本；先核对 HEAD，另从本记录所在固定提交只取 `experiments/p0_joint_gate/`（不要切到该准备分支后声称生产树是新候选）。工作目录为候选根。单独准备只读官方 rc.4 源码并令 DSH_RC4_SOURCE 指向它；OLD_PATCH 取临时路径，不写入提交。需要 Python Pillow、Node 及目标包锁，不连正式模型或桌面。

```sh
git rev-parse HEAD  # a80771d8e712009eea94338c3a3c045912349d79
git show 6d421c246c341f9dc9ce85ea16622c883e1b91d2:packages/xk-agent/desktop.patch.yml > "$OLD_PATCH"
(cd packages/xk-agent && npm ci --ignore-scripts --no-audit --no-fund && npm test)
python3 -B -m experiments.p0_joint_gate.joint_at_ff73893
python3 -B -m unittest desktop.control.test_target_scope
python3 -B -m experiments.p0_joint_gate.image_receivers
node --no-warnings experiments/p0_joint_gate/eligible_loopback.mjs "$PWD/packages/xk-agent" "$OLD_PATCH" "$PWD/packages/xk-agent/desktop.patch.yml"
node --no-warnings --experimental-vm-modules experiments/p0_joint_gate/source_probe.mjs "$DSH_RC4_SOURCE" --expect-baseline "$OLD_PATCH"
node --no-warnings --experimental-vm-modules experiments/p0_joint_gate/source_probe.mjs "$DSH_RC4_SOURCE" --expect-suppressed "$PWD/packages/xk-agent/desktop.patch.yml"
```

**判定：** 当前专项未发现需再改生产的 P0 反例。真实模型/新入口仍需要逐接收方的授权与可见说明（尤其 Files 上传与 Messages 内联/引用），最终正文、标识头、真实提供方路由/保留/费用、多个适配器/工具/MCP、原生设备的分别验证；用户必须能拒绝。不从已有两种许可推导以后也允许其它转送。失败保留已送或未知；不重放。未签产品或发布验收。丢弃该实验分支不会变更任何生产行为或撤回外部提交。
