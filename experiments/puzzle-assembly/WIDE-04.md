# 广域探索 · 第四批（2026-12-23）

以最新 main [6d421c2](https://github.com/weiyu199173/KouWen/tree/6d421c246c341f9dc9ce85ea16622c883e1b91d2) 为基线：主线 1.6 已限定验收，当前 **1.7**。此页仅归档新增固定源码，不能改变 CORE、TASKS 或真实入口。

在前 3 批的基础上，**新增 12 个文件、12 个此前未收录的项目**；12/12 固定路径在归档前重新读回。研究员已将即刻相关的撤销/接收方边界直接给主线和运行时审查。主要价值不是再引一层框架，而是从成熟领域提取可复测的规则。

## 直接给 1.7 和后续准入

- 实例和修订号必须**分别**核对（Kubernetes Preconditions）；派生回调或票据也随原能力撤权（Cap'n Proto）；已生成但尚未交付消费端的结果需恰好一次清理、零执行（Kotlin coroutines）。
- 策略异常或必填授权条件缺失时先拒绝，不移植 Cedar 的错误跳过默认行为。
- 对最终请求记录目的服务和次数；查清 307/308、自动重试、透明 retry 及 SDK 的内部重新派发。**已核对 DSH 官方 rc.4 Messages、Files 均使用 redirect:'error'**；Undici 是防御设计对照，而非当前项目已存在的网络泄露。
- 新技术按适用范围交付：键鼠输入所有者配对；独立盲测按应用/会话分组；恢复需计划、授权、写入、读回；解包路径与安全写分开；未签名包的时间/顺序/权限复现。

| 记录 | 固定源码 | TASKS | 可取与限制 |
|---|---|---|---|
| W4-01 | [apiserver/interfaces.go](https://github.com/kubernetes/apiserver/blob/6cf60905845f0997abb9b3dafc078c7b87d94cfa/pkg/storage/interfaces.go#L130-L170)（Apache-2.0） | 1.7、1.8 | Preconditions.Check 分别比较活实例 UID、版本；nil 可跳过不照搬，非已发现 bug；不引 Kubernetes |
| W4-02 | [capnproto/membrane.h](https://github.com/capnproto/capnproto/blob/b1dd448f0d1df967b8381e1976d8592876c706db/c++/src/capnp/membrane.h#L98-L148)（MIT file） | 1.7、4.3 | onRevoked/allowFdPassthrough 使返回/传入派生能力也受撤销域约束；裸 FD 交出无法由 wrapper 收回，不引 C++ IPC |
| W4-03 | [kotlinx.coroutines/CancellableContinuationImpl.kt](https://github.com/Kotlin/kotlinx.coroutines/blob/c4b492a719ab8e944c183cb7f00d8ba494fc2715/kotlinx-coroutines-core/common/src/CancellableContinuationImpl.kt#L493-L517)（Apache-2.0） | 1.7、3.3 | 已生成但未交付结果撤销要恰好一次清理、零最终动作；只借调度用例，不引 Kotlin |
| W4-04 | [cedar/authorizer.rs](https://github.com/cedar-policy/cedar/blob/02bc0852b5e2e2d5b1d74085cda36382284b84e2/cedar-policy-core/src/authorizer.rs#L211-L264)（Apache-2.0） | 1.7、4.1 | permit 与求值失败 forbid 的真值表；KouWen 风险决策遇错/缺项先拒，不采用 Cedar 默认 |
| W4-05 | [undici/redirect-handler.js](https://github.com/nodejs/undici/blob/685ab2a180b0eaf1c72529aee634856f9477f612/lib/handler/redirect-handler.js#L75-L177)（MIT） | 1.7、3.1、4.4 | 307/308 重定向可能再次送正文，仅去敏感头不足；目的服务授权绑定；未证 DSH 使用此路径 |
| W4-06 | [grpc-go/stream.go](https://github.com/grpc/grpc-go/blob/80aaccd1c86767b29ba11a7a2486a4c6a5fba51b/stream.go#L792-L839)（Apache-2.0） | 1.5、1.7、4.2 | attempt commit 后丢 replayBuffer，透明 retry 与普通 retry 不同；记录实际末端次数，不引 gRPC 或将 transport commit 当成功 |
| W4-07 | [Karabiner-Elements/pointing_button_manager.hpp](https://github.com/pqrs-org/Karabiner-Elements/blob/61287503e9104994ab1f79327a3993ff0e824adc/src/share/pointing_button_manager.hpp#L59-L108)（Unlicense root, own file; deps separate） | 3.6、6.5 | 同设备 ID/按键/press_id 配对，断开仅清自己的键；不带 press_id 宽松配对不可用作归属，不装驱动 |
| W4-08 | [PowerToys/KeyboardEventHandlers.cpp](https://github.com/microsoft/PowerToys/blob/37b0f11a3d933f1227828e1cb70d570d434f42e1/src/modules/keyboardmanager/KeyboardManagerEngineLibrary/KeyboardEventHandlers.cpp#L278-L340)（MIT） | 3.6、6.5 | 仅一次按键与组合键分离，替代注入被拒不无声吞掉真人输入；不装全局 hook/强截、标志非身份；UIPI 拒绝应暂停 |
| W4-09 | [scikit-learn/_split.py](https://github.com/scikit-learn/scikit-learn/blob/f8b5af7c3b8b4187b2f27417239a2cfda7e332d9/sklearn/model_selection/_split.py#L2066-L2165)（BSD-3-Clause） | 2.8、6.8、7.7 | 按应用家族/会话分组划分盲测；不可随机拆相邻帧，多折组可重叠；冻结一次封存 |
| W4-10 | [restic/restorer.go](https://github.com/restic/restic/blob/20a603e98f42a64b56015d9ca8d88ce78440edc8/internal/restorer/restorer.go#L641-L700)（BSD-2-Clause） | 5.5、7.5 | 恢复计划、覆盖/删除授权、写入、独立读回分离；VerifyFiles 仅本次普通文件，非完整档案；不接网络后端或删除默认许可 |
| W4-11 | [libarchive/archive_write_disk_posix.c](https://github.com/libarchive/libarchive/blob/2d3a853910193791ca11e71784542603e17f4924/libarchive/archive_write_disk_posix.c#L3252-L3310)（Modified two-clause BSD file; retain notice） | 5.5、7.5、7.6 | 安全写与解包路径策略分离，独立空暂存按类型/路径/清单验收再切换；无 symlink 需求先禁；Windows 另证，不接所有格式 |
| W4-12 | [rules_pkg/build_zip.py](https://github.com/bazelbuild/rules_pkg/blob/9b20f87d5eb1afc2e1e4856fc791d72ada3af947/pkg/private/zip/build_zip.py#L198-L259)（Apache-2.0） | 7.1、7.2 | 固定 UTC/ZIP 时间、清单顺序、权限及压缩器版，比较未签名产物；读取宿主可执行位，非即跨平台可复现，不换 Bazel/不签名发布 |

补充方法参考（未纳入固定 Git 项统计）：[Debian reproducible-builds reprotest 0.7.30](https://sources.debian.org/src/reprotest/0.7.30/reprotest/build.py/) 对构建路径、枚举和 umask 扰动的独立校验。没有下载或运行这些工具。

## 交班

- [结构化本批数据](manifest-wide-04.json)。
- 前三批与原两组预拼、1.7 预审仍可经 [第三批总索引](WIDE-03.md) 定位。
- 主线当前独立修复 1.7；其他实验的最新增量待各自固定提交。所有候选许可证、依赖及资产须在实际接入前核实。不引 Kubernetes、C++ IPC、Kotlin、gRPC 等额外运行时，也不改变原 UI、DSH唯一运行时、同桌面路线。
- 下一次建议只按主线或预拼的确切缺口继续搜集，不为数量扫列表。
