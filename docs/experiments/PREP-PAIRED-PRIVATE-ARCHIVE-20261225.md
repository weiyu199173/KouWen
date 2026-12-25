# 原官方桌面配对：显式私有本机档案接缝（准备，不是验收）

独立候选父：`29bbe316cd14bf2d3b6c06e1f1de1301957e0c3e`，
tree `cfd4cf4705f188a0059e681cd6474dbda9ce9739`，即 B 最终联合锁。
原 P7 真机单句和官方文字的证据、原默认临时档案、原正式工作台、语音/设备授权、
CORE 与 TASKS 七阶段各八项均不变。用户 12:24 已明确只在云端开发，
下次本人另行联合实机；本次无用户机、外部模型、原音、屏幕、输入或官凭据读取。

## 缺口与最小实现

旧实际配对入口在 `desktop/qa/native_official_companion_text.py` 里
每次创建 `TemporaryDirectory` + 原 `Assistant(state.sqlite3)`，退出时
删除本机原任务历史/真实受理会话关联。官 DSH_HOME 是另一套已由用户配置的
独立持久档案，不能由此恢复本机旧权。

只增加显式 Linux 启动参数 `--local-archive /已选/私有档案目录`；
不带参数仍为原路径及原临时删除生命周期。不改变旧 P7 单句/单文字、普通
原 Host/SQLite/官方插件、官方 DSH_HOME、本机角色、工作台或权限。该选项不是
旧记录导入器、官客户端导航凭证、小球的独立工作台或自动跨重启续办功能。

* 首次只允许新建或空的 owned 0700 叶目录（已有父目录、绝对规范路径），
  0600 单链接原数据库；不允许官方档案的祖先、子目录或自身，不允许任何未绑定
  的旧数据库/未知文件、符号链接、硬链、错误权限。保留原 SQLite sidecar/
  owner/撤回文件的有限名字；不清理或推断古老未知文件。
* 官方 Profile 只使用先前实际选定 DSH_HOME 与 profiles/desktop 的已有
  `capture_desktop_profile` 目录身份检查，不读官档案内任何配置、历史、Key，
  不以该元数据声称官方账号、实际会话存在或当前模型可用。私有 0600
  `.paired-archive-v1` 只含绑定版本域下的摘要（官方规范路径及目录实例、
  本机目录与 DB 实例）；不写路径明文、SessionId、任务正文或密钥至标记。
  更换官方档案/DB 实例拒绝重开；不提供复制/备份/恢复迁移（另需安全机制）。
  原目录 0700/库/标记 0600 并非加密或对抗同 UID 任意恶意程序的沙箱。
* 整个实际配对生命周期持有原档案目录的 Linux kernel 非阻塞排它 flock，
  包括正式官 App 启动前及原 Host 停止/释放后；其他遵守同接口的启动进程
  立即拒。掉电/崩溃由内核释放，不接管旧持有者。首次创建的半成档案或不支持
  权限/锁的文件系统拒绝，不覆盖、不自动修复、不自动重试官任务。
* 复用原 Assistant/Host/原 delegation.start/原 `host_life` 死亡及活性证明。
  仅显式档案额外检查原官方目录/本地目录、DB 与标记的真实实例；曾观察替换
  的本次实例永久失效。正常原关闭走原 Stop；异常路径仅关闭**本次原
  Assistant 自己创建的本地活性见证**，不重试共享 revoke，不伪写旧终态。
  原观察日志若留 observing，是历史中尚未证实的事实，不是活跃会话、续送、
  已成功、已撤回或重新授权。新 Host 从 idle、无旧委托/receipt/source，
  新独立 pairing + 用户明确新目标才能进入原限定 P7。跨 profile 的私有
  accepted Session 关联不能借用；关联依旧不暴露给 renderer、历史不能
  自动导航，官 session/Client Peer 本轮未验。
* 数据保留行为须明确告知本人：显式档案保留原本机 SQLite 已有内容，包括
  固定阶段/任务身份/原私有受理 Session 关联；现有委托记录也可能保留普通
  文字目标（语音转写属于文字）及独立未知暂停/崩溃状态。没有新增原音、屏、
  原官完整对话/附件、API Key 或 pair secret 保存。原 `task_history.forget`
  删除当前档案/项目观察日志及关联并轮换 epoch；不是删除官工作台历史、
  其他项目/档案或所有本机资料。测试用原 Host 本机清除命令，未改变 P7
  任意文字作为任务的现有键盘语义；正式用户清理 UI、加密、可迁移备份/恢复、
  长期角色/记忆整理仍属后续事项。

## 云端实际软件证据

`python -m unittest desktop.qa.test_paired_archive ...`。新测试实际调用
原 launcher CLI 参数/档案分支，替换**实际官 App 启动/设备段**为真实原
CompanionHost + 原 OfficialDesktopLink JSONL/HMAC/accepted 解析 +
现有明确 MemoryPeer。实际独立 Python 子进程、目录真实 kernel flock、
原真实 SQLite 状态与事务（非 mock 持久层）。二次进程各有自己的配对实例，
没有实际 Unix socket 对端身份、正式已装官 Client/Agent/model 或真实用户数据。

* 两独立进程实际完成原六阶段，各一个全新 P7 task / 假官收据、次启动读到
  上一完成记录与私有 Session 关联，未激活旧 task/权限，真新提交才生成不同 task；
  私有 Session 未进 public snapshot。一次进程中第二提交仍拒。
* 真实进程 `os._exit(0)` 前已受理，DB 中 active=1、观察仍 observing；
  第二进程实际内核锁可取、原 live owner 无效，无旧权，显式新目标新 task，
  旧行仍 observing，未伪补终态。异常退出档案 lease 独立关闭仅本次本地
  owner witness 的另外负例仍保留 active=1，不自动 Stop/retry。
* 两个档案和两个项目的原真实 SQLite 记录隔离，原 forget 删除仅所选
  项目记录/私有 Session 关联，重新启动仍无；其余项目/档案保留。
* 真实另一进程持档案锁时拒，正常释放后新进程可开；目标错误权限/老无
  marker DB/目录与 DB 替换/标记替换/符号链接 sidecar/硬链接/官 profile
  变化均拒。实际 CLI 失败在新配对/官 App 启动前退出2。默认临时 helper
  文字、语音路径依然退出删除。
* 初轮新 7 项实际 6 过，1 测试自身在仍持锁时错误期待 ValueError（实际
  正确 BlockingIOError）；改为释放后独立测试 profile mismatch，并加
  DB/marker 替换、异常 witness 清退等覆盖。不改变该处生产锁门。
  中版新8/8、原关联合计54发现53过1既有资源 skip。最终 55 项实际
  54过、1跳过（原 Three 本地 archive 未提供），5.644s exit0；含新9，
  旧 P7 原文字、focus、accepted/epoch、私有 bubble resolver、task history、
  delegation，`git diff --check` 过。没有读取旧真实资料。

## 下次联合真人测试（现在不要执行）

只在本人明确授权保留本机文字/观察档案、指定可用的**新私有空目录**，
并确认同一真实官 DSH_HOME、原正常官 App 已完全退出后，原已审 P7
启动命令追加 `--local-archive <该绝对目录>`，其余原启动、Key、
配对、单次权限、语音本人独立确认保持完全相同（不新增 `--submit-once`
、不代开麦，不另起官工作台）。同档案第二次启动先看旧任务事实未自动续，
本人正常新发一条自由目标才有原实际新任务；实际 UI 和原官 Client/历史
导航仍单独实物核。无参数是原默认回退；不搬移、修改或自动删除旧档案、
官方资料。不得把这片接缝写成4.6/5.1或听-看-操作-独立核验-R7已验收。
