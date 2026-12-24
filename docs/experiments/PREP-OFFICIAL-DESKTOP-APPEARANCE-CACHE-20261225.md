# 官方设置到原浮球四字段本地同步（工程候选）

续接独立设置页 a53b053b3239aeb19a00935b9c3f313a1dc84c74 的受测同树 e8622c51ba235842e6d9f81dd9788e69a7c665ce。用户要求直接在已有官设置中控制浮球，四个纯外观字段不建立额外网络或任务控制通信。唯一官方配置为权威；原 XDG bucket 中另存只读视觉 cache。不得把这条路径复用为麦克风、授权、敏感输入、任务或模型信号。

- 官方插件的本身 schema 已核、已接受的 volatile Config values 初次加载及其原变更时，经 exact 四键/range/bool 验证，写 canonical `XDG_DATA_HOME/kouwen/appearance/accepted.json`（未设置则普通 local share），新子目录0700、本人文件0600，无用户正文/密钥/授权/会话字段，无外发。原已有 `kouwen` 父可能0755，保其真实权限不chmod，只要求本人所有、无 group/world write；新子目录必须真实私有不链接。临时独占文件→固定名 atomic rename，拒未知多链接、不安全owner/mode或链接，异常不冒称更新。本地缓存不是权威配置文档或物理UI证明；晚些实际关闭官方App仍可保存最后接受的四个视觉值。另一次有效官方设置同步才改变；不为了这条路径打开任何设备。
- Python `desktop/assistant/official_appearance.py` 只读固定cache，严格 data root/current owner、目录/payload权限/区间/重复键/大小、不接受任意路径或新键。文件缺失/异常返回None，原未收到新值保持原外观。Node writer 与 Python reader 是同一个固定路径，非另一个插件配置源。
- 原 `pet.js` **独立可摘 hunk**：在原 `render(s)` 仅消费真实 Host `officialAppearance` 精确4键，更新已存在 preferences，在值变化时使用原 `applyAppearance()`（不写 sessionStorage）。有有效官方值时禁原旧外观写控件，未知/缺失恢复原控件可用但上一视觉值保留。原 reduce-motion、forced colors/透明、光场fallback、麦克风及操控安全逻辑不改变。原玻璃 CSS/现主线另候选，主控合并时只取本hunk，不用旧4d全文件覆写 A 新改动。
- **待组合的最小 Host 接缝（这里不改 A/共享 launcher）：** 在最终真实 `CompanionHost.__init__`（focus候选 e96a6a7…）仅从本次已有原 launcher 可信 `data` Path 取 `appearance_data_root`（真实 canonical、非fixture），保其他默认入口无字段。在 `snapshot()` 既有 state 构造后读 `read_official_appearance(self._appearance_data_root)`，必要时持 Host.lock 重核未关闭及 same root；只有非None加 `state["officialAppearance"]=value`。不要从 HTTP payload/页面/模型接目录或设置命令。Host snapshot/实际官安装/用户原窗口变化仍待主控联合。正式设置页显示保存是官偏好保存，非窗口已即时确认。

## 实际软件证据

```
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.assistant.test_official_appearance -v
node --test packages/dsh-appearance-settings/test/settings.test.mjs
node --test desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_task_briefing.cjs
```
真实 Node publish →真实 Python reader 的虚构临时目录专项2/2 .645s（首次/后续值/正原父0755不改/私有0700/文件0600/无残临时、非法额外键、越界/重复JSON/权限/硬链接/软链接拒，不碰其目标文件）。原设置 pure6/6 .165s。原DOM新首次1断言差浮点末位（测试误用 `*.8`，原 renderer 是 `*80/100`，未修产品公式）；按原公式改测试，最终 **原JS 93/93** 1.458s，验证原实际 CSS variables/dataset/passive control、无本地prefs写/无网络命令。原Node/DOM是替身，不是官实际 GUI。在真实 Host 选定 data root 入口尚未合；没有官真实profile读取/写入、真实APP/麦/屏/输入、真实API。

新唯一设置包版本0.1.0-preview.2（早前preview.1未安装，不复用旧缓存版本号）；确定性本地tar SHA256 **0c01067f6fbb9a08b121a2784e632fa8d30d34e32e6798d485cf4b6105a599ee**，精确8个0644包内文件（无安装脚本/用户内容）。未安装。先空白profile受控CLI及真实官包 schema/slot加载确证，再按主控授权在原正式官App看一次真实设置→同一个小球变化；不弹第二假工作台。
