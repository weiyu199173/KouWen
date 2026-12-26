# P7 原启动器的本地离线资产核验（7.1 / 7.4 小切片）

基线：[main adc6d0f](https://github.com/weiyu199173/KouWen/commit/adc6d0f090c6f2b12340bdcf4a32fe7b38f22a60)；实际联合候选 [29bbe316](https://github.com/weiyu199173/KouWen/commit/29bbe316cd14bf2d3b6c06e1f1de1301957e0c3e)，tree `cfd4cf4705f188a0059e681cd6474dbda9ce9739`。保留 CORE、TASKS、原 P7 官应用/插件、真实同会话、现有小球美术和明示授权；不是完整软件交付验收。用户要求本轮继续云端完善，晚些统一实机；未接触本人机。

**实际断点：** 原正式入口 `desktop.qa.native_official_companion_text`（基线 blob `44ec8151a475d6dfdf4f39f1d141856d1984457c`）只有真人文字/语音配对模式，必须先填已配置官目录和已正常退出声明；官 AppImage 不匹配时静默退出2，普通网页资源检查还在创建私有配对目录之后。用户在真正安装或开球前不能通过同入口离线核固定资产。已有原官 AppImage 0.4.0-alpha.1 与 P7 真人单项成功，不因此创建第二工作台或改原官配置。

## 用户可先单独做的检查（实际新入口）

在**当前完整代码的仓库根目录**、已经自行取得并明确核对的绝对普通文件路径，运行：

```
python3 -B -m desktop.qa.native_official_companion_text \
  --verify-local-assets --appimage /absolute/verified/deepseek-harness.AppImage
```

默认原 WebP；如要核用户已选暖色高画质的同一正式渲染接缝，只在上条命令追加：

```
--orb-renderer three --three-archive /absolute/three-0.180.0.tgz --orb-quality high
```

Three 省略 quality 是原 balanced，WebP 不允许 Three 参数。检查模式与实际文字/语音配对互斥，拒绝官 profile 路径、已退出声明和自动提交选项。不会创建工作区、配对目录、SQLite、Host/socket 或 native runtime，不安装、执行资产、访问官配置/Key、启动 GUI、麦、屏、输入或模型，不搜索已安装应用，不自动下载。退出0仅说明**必要静态资产的局部核验通过**，不证明安装、插件加载、实际 profile、设备、安全沙箱、WebGL 硬件、长期热负荷或官方服务可用；正式启动仍须原全部声明和本机原有权限门，届时重新核资产。

检查复用原实际官 AppImage 锁（大小、执行位、SHA512）与原 `Host._check_web_assets(timeline=False)`、正式 `prepare_paired_three_assets`；保留原 WebP 图片缺失时的艺术回退契约，所以不冒认每张可选图层已核。官 artifact 不符时返回固定、易读的路径/不存在/不可执行/版本或校验/读取失败原因（无路径/原始异常文本）；非正规或符号链接在读取前拒绝，打开时核同一 inode 与普通文件；不承诺跨下一次启动的文件身份。原正式模式同样提前进行这些静态检查，仍须正式官目录和原退出确认。新增 Three 附加静态资源非空检查，缺/空即拒绝，本地锁/原单渲染器/真实状态/退档不变。纯检查不修改锁，也不以替代下载回退。

## 固定来源、原 P7 复现与回退

- [官方 develop 0.4.0-alpha.1 Linux x64 预览 AppImage](https://download.deepseek.com/dsh-desk/bin/linux-x64/develop/deepseek-harness-0.4.0-alpha.1-linux-x86_64.AppImage)，原已核 411320769 字节及 SHA512 `08016a7678625a02b691cdc0ca8a6835b361a744697c986bdde653df98bd58f9cd8533865b4ff2e5ccb0e28ee382f6682b3a5e688eef1ee8ec85480476f014e0`。保原发行来源实证 [PREP-OFFICIAL-DESKTOP-BASE-DECISION](PREP-OFFICIAL-DESKTOP-BASE-DECISION-20261225.md)，本轮未重新下载或运行大官包。
- [Three.js r180 官方 npm 包](https://registry.npmjs.org/three/-/three-0.180.0.tgz)，7750248 字节，SHA512 `a3eab2700319ae1f93b04d351aa594c5420a47500bd12f29abbcc3918390c3c1aa7d7f1bf15a022985281db8625f98feee1afc5ecb870d553afa09102502a0f7`。当前 cloud 实际下载并验证；仍验两模块和 MIT license，运行时离线，不重新设计已认可暖色场景。
- 原 `packages/dsh-companion-bridge/pack_local.py` 从当前精确候选运行两次（各自新输出目录；仅打包，无安装/发布）：
  `python3 -B packages/dsh-companion-bridge/pack_local.py /absolute/new/private/output`。
  实际生成 `kouwen-dsh-companion-bridge-0.1.0-preview.7.tgz`，19779 字节，两份逐字节一致 SHA256 `b93630a94129ee617591aaf081201a339a6cdf598c404c0a31ad56de0377e7e6`，等于原已冻结 P7；未改插件 README、manifest 或任何包内文件。不读取已安装官 profile 确认插件状态；需要实际安装/加载/真服务另在负责人明示范围核。回退只回原 29bbe 的启动文件与检查增量，或正式使用原 WebP；正常官方应用自身保持原状。

## 真实软件证据（非实体安装/官进程）

```
KOUWEN_THREE_QA_ARCHIVE="$PWD/.qa/three-0.180.0.tgz" PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.qa.test_official_local_assets desktop.qa.test_paired_real_three_renderer desktop.qa.test_native_three_orb_preview desktop.qa.test_native_official_companion_text desktop.qa.test_official_workbench_focus desktop.qa.test_native_official_voice_pair desktop.qa.test_paired_three_history_joint desktop.assistant.test_official_appearance desktop.dsh_visual.test_linked_effect_brief -q
```

定向新5 + 原实际 paired 4 合计 **9/9**，4.048s；扩展联合 **52发现、44通过、8原环境skip**（16.037s；官语音模块及Unix资源），exit0。实际模块 CLI `python -B -m ... --verify-local-assets --appimage missing` 无显示/配置环境返回2及固定可读错误；正例使用小型虚构可执行文件，仅替换本地测试 SIZE/SHA，真实原校验算法和静态文件/锁定 r180 包不替换，WebP/Three balanced/high，坏tar、空渲染脚本、缺静态资源、不可执行、同长度错SHA、缺文件、符号链接/FIFO等均覆盖。所有离线正例强制禁止实际 app/子进程、GUI、Host/profile、临时目录/配对创建。实际原受控 HTTP/SQLite 用户任务、回执、Stop 复用原替身，不发真实服务。未验完整发行、官实际本体正例（沿用历史已核锁，当前只用小虚构文件）、实际安装及用户真设备；7.1/7.4仍按原TASKS未完成。
