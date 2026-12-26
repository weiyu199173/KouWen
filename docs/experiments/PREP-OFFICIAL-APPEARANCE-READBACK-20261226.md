# 官方「叩问」外观设置：真实公开官模块读回与界面收敛（准备）

父基 `29bbe316cd14bf2d3b6c06e1f1de1301957e0c3e`
(tree `cfd4cf4705f188a0059e681cd6474dbda9ce9739`)；核正式历史
`adc6d0f090c6f2b12340bdcf4a32fe7b38f22a60` 的 START-HERE/CORE/TASKS/STATUS。
未取另一个档案候选、未合 main。本人 07:01 已选原官 DSH 设置页在 Agent 预设后加
「叩问」，而非重新造设置/工作台；此片只四原外观偏好、不触模型/配置 Key /
麦克风/电脑权限、不改原球、原手势、默认/CORE/七阶段或原验收。

**已存在，避免重复开发。** `packages/dsh-appearance-settings` preview.2
已定义官 slot/id/order21、原 volatile Config、接受后写四字段缓存，到原 paired
Host 的 `officialAppearance` 和原 pet.js / Three 或 WebP 渲染。此前原官
Desktop 0.4.0-alpha.1 **本人实机安装及 Host 初始缓存真实成功**，实际
Client 编辑与原球变化未确认，见
[原本人启动证据](REAL-OFFICIAL-DESKTOP-UNIFIED-SETTINGS-START-20261225.md)。
既有官 Client slot / host apply / 同一个原球都保留。本轮不增加新服务、
自研设置窗口、Redux/新持久化或额外 IPC。

## 精确官方接口与实际缺口

已核公开 tag e018ed8b99eca2bef24dcd5299146e4e9ab002c4 的
[ConfigForm types](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/client/ui-settings/src/client/config-form-types.ts)
blob41fc3bf7…、[ConfigForms](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/client/ui-settings/src/client/config-form.ts)
blobf09c3f33…、[Settings Host](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/settings/settings/src/index.ts)
blob0e6d2323…；官 `mutate(ops,expectedRevision)` 真实返回接受/拒绝布尔，而非
最终窗口效果；官 `whileServed` 只在 exact namespace 被服务期挂原框架槽。
真实 Loader 先更新已接受的 volatile refs，再在本 fiber 发
`loader/volatile-update`，原桥监听确切有效。实际公开版包的版本、注册器
和 schema 已按 npm 固定 SHA512 核实，**不等同此前 AppImage 实际构建
30555dc7…**：公开 npm General 客户端 lib/client.js SHA256
8042c600929f5aa94bd5459f9c439b5bcf18051bbb53f43b8fa15553fda79b38，
此前 AppImage 实物该文件 SHA256
144448349f3aaa196bdb3c69f9623bbef181cbb891dfb62e8bd34442df10f1bf。
本轮实际执行公开 npm Settings Host lib/index.js SHA256
a5a49667701ca1d82ac6ec735b897d4ae85fc721c47033be8ef07ef458c6851b，
官 Client ui-settings/lib/client.js SHA256
2fd0248b91df73239f2d094330f7e401860e4095556069917181da1ff8218611；
其他 SRI 及固定版本在本包独立测试准备器中，无安装脚本或 provider。

**实际红。** 原 preview.2 在官 Host 接受本次改值之后、真实官 ConfigForms
折入应答之前，若另一个正式设置编辑已通过官 Host 写入不同的四值，原
`saveAppearance` 返回 true，虽然官当前读回和实际缓存已经是另一个真实值。
在本轮真实公开官 Settings/Loader/ConfigForms 受控局部输送夹具重现，
`accepted is not exact current visual readback: true !== false`；
原相同实际官链接正常保存、旧 revision 拒、重载及 reset 此前已绿。
最初一次夹具误取官描述字段 `presentation.autoGenerate` 而实际为
`autoGenerate`，在进入业务断言前 TypeError；只修夹具后得到上述真实红，
不将其混成产品故障。

**最小改动。** preview.3 保原采用的官方唯一表单/共享写入与
`settings.section`，无任何新配置字段。只准四值写入已读的原 revision；
保存后必须原官方 snapshot 为 ready、revision 不倒退且四值精确相符；
恢复默认必须使用当前官方继承 base 同样精确读回，不擅用本机猜的默认。
官方接受但读回不同/缺失、错误或冲突，不能显示提交目标已确认，不自动重试，
draft 保留/核对新设置。不可用/只读提示，去掉此前不可操作的未来语音与
操控样板；原实际语音、操控授权入口皆不动。旧安全缓存异常仍无新
`officialAppearance`；浮球保留之前视觉值和既有局部备用控件，不因官
设置保存成功即冒称实际窗口变化。未改原 Node publisher/reader/Host/
renderer/style 或四项的默认、区间、系统无障碍优先。

## 实际受控证据与复现

真实公开官 Cordis 4.2.2-alpha.3、Loader 1.2.2-alpha.3、Schemastery
3.20.2-alpha.3、SettingsForms/实际 builtin Client ui-settings、Client
Store 及原真实 plugin apply/ConfigForms/实际原四值文件到真实
`CompanionHost`/SQLite/snapshot（单独 Python 子进程）。**仅**原官方
profile editor 文档/传输/RPC/React 槽壳为虚构替身；模拟文档明确是本轮新
私有 JSON，不是已装 AppImage 的真实官方 profile 持久化、原桌面 UI、
真实 Client Peer 或任何真实模型。实际 Loader 写/事件、官方 schema/
Settings CAS 和 Client ConfigForms 的 decode/mutate/镜像均真实官公开软件，
不是以自写假表单代替。真实初始四值、真实修改、同一虚构持久文档重新启动
实际官 runtime、旧 revision 拒、实际竞争应答未确认、实际文件权限故障
保原缓存且原 Host 无新值、恢复默认及所有真实 Host 读回均通过。虚构四值
输出只有固定布尔，未保存任何私人内容/密钥。

可重现（不运行个人安装目录；普通单元测试无需这些资源）：

```sh
# 上一步仅从所列固定公共 URL 获取十个小 tar，命名为清单首列。
python3 -B packages/dsh-appearance-settings/experiments/prepare-official-alpha1.py --list
# 本步骤全离线校验每个 SRI/package ID/version，安全解包到全新临时目录，
# 不调用 npm/pnpm、install scripts 或官方 App。
python3 -B packages/dsh-appearance-settings/experiments/prepare-official-alpha1.py \
    <公库十个已下载fixture包的目录> <尚不存在的隔离fixture目录>
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS \
    node <隔离fixture目录>/official-alpha1-settings.mjs "$PWD"
```

末版实际从新验证目录复跑成功，输出
`actualOfficialSettings/actualOfficialClientConfigForms/actualLoader/actualP7HostSnapshots=true`，
全部场景 true，`officialApp/nativeGui=false`, externalModel/device=0。
包专项7/7 .254s（含新增普通替身读回及实际原4控件/no占位），
原 Python 外观/Focus/P7 13/13 2.355s；同组 Node184发现182通过、
2原Three真实离屏资产未提供跳过1.375s（含包7、原 DOM /简报/bridge/
Three 公共控制，重叠计数不相加）；源码 diff --check 过。
本次确定性本地包（不安装）：
`kouwen-dsh-appearance-settings-0.1.0-preview.3.tgz` 7329字节，
SHA256 `88be7432f18b0b184ffe2faa7946dc8df39a19896bc307cfa9ffdbc56d5fea40`。
只有原8个包文件；上述离线测试工具不包含在安装包。

**真实联合验收仍未完成。** 等本人主动要求才在同一官方安装/已配置档案通过
原管理器装准确版本，打开官方同一设置「叩问」→移动一个滑杆/轻触切换→保存，
核官已读回的四值和同一个现有小黑洞实际视觉变化、恢复默认及下次启动值；
不打实 API、不要为此开麦、屏或鼠标。必要时保持已安装 preview.2 和此前
既有局部外观备用，无自动升级、迁移或配置覆盖。本次不改变R7/2.2/2.3及
其他真实功能验收颜色。
