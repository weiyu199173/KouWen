# P7 原入口：资产已齐后可理解的启动拒绝与恢复指引

独立父基 [fdd17ad](https://github.com/weiyu199173/KouWen/commit/fdd17adbc0d4ebe5dfd92cf30653c883811d6669)，tree `db36cdbf0c5e3c1945b27dfc212c7795d3a0fdbe`。
对应 7.1/7.4（原完整交付与首次配置仍未验收）。本轮继续云端，未触本人机、真实 API、账号、用户档案、麦、屏、输入或安装/发布；不改变 CORE/TASKS、官方 P7、同任务、原渲染、语音、授权或原默认。

**实际旧断点与窄修。** 同一真实 `desktop.qa.native_official_companion_text` 入口资产通过后，已有 profile、当前 XDG_RUNTIME_DIR、Wayland、专用空工作区、普通用户命名空间检查、原 native preparation 任一失败，原返回 exit2 但 stderr 为空。用原入口与临时虚构文件、仅两个准备函数失败替身，在原 fdd 源实测新断言 **6 个子场景均红**，.019s（没有实际启动）。保留相同六个通过条件、顺序及资产核验、原 CLI/实际启动路径；只给固定中文拒因和下一步（缺路径/读取/工作区创建/新配对目录失败也固定拒绝而非漏原异常）。仅尝试 rmdir 本次新建的空配对目录；无法确认移除即告知，不清理现有目录、不重试、不降级沙箱、不换/装/启动其它应用。拒因不含实际私路径、异常内容、密钥或资料。离线资产通过增加现有 `desktop/qa/README.md` 的指引；该页补真实同官 P7 模式的安装准备、正常同一档案启动、失败/回退和 Win/mac 原生依赖分界（不是为该两平台签核正式配对）。

**实际软件回归。** 修后新拒因测试同一原入口，6 旧反例与另2个创建失败子场景全通过；旧虚构工作区非空/错误类型文件均原样保留，新配对创建失败不启动。新测试及原实际离线检查/原 P7 Host 定向共 **11/11，2.994s，exit0，0 skip**：

```sh
KOUWEN_THREE_QA_ARCHIVE=/absolute/verified/three-0.180.0.tgz PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -q desktop.qa.test_official_local_assets desktop.qa.test_native_official_companion_text
```

使用实际原已锁 r180 tar、虚构本机文件/SQLite 与原回环 Host；禁止测试调用真实 native program/App/实际外网。原 P7 子树 `d1ad29f52da842520b45bfb29caec611f1282e3b` 完全未改；再次运行原 `pack_local.py` 在新私有临时目录生成 19779 bytes/ SHA256 `b93630a94129ee617591aaf081201a339a6cdf598c404c0a31ad56de0377e7e6`，未安装或发布。源码 diff --check 通过。回退此片三个原文件的新增差量，既有资产核验和 P7 包保留，不移除/清空用户配置。实际官 GUI、正式设置、真实 profile、安装、真实硬件与完整 R7 尚须本人另批准验证。

## 2.3：独立 P8 双句真实官 App/Unix 仍待具备环境

公开隔离 runner [72c10985](https://github.com/weiyu199173/KouWen/commit/72c109853b0fe34c6ca0bf435b8431f329dc8a12)，tree `fc91557ab1f4a8d419fb91f3f487fea6ffed5fca`，云端确切 Git fetch + archive 后**执行原模块唯一只读前置核验**：
```sh
python3 -B -m desktop.qa.native_official_revision_desktop_fixture --preflight-only --appimage /absolute/previously-verified/official.AppImage
```
以此前云实际锁定但本轮已失的官方 artifact 路径运行，结果 exit2：linux=true，bwrap/unshare/xauth/python3/git=true，**Xvfb=false, exactOfficialArtifact=false**，privateDiskCapacity=true，realProvider=0,device=0。现云不含该 411320769-byte 官 AppImage、未设 DISPLAY；普通 `unshare -Urn true` 曾成功不证明 runner 的 bwrap only-lo/嵌套 Electron sandbox 可用。没有启动 inner、重新下载大包、安装 Xvfb、复用其它显示器、降低隔离或再跑替身。真实 P8 同官方 Provider/Unix/GUI 验收未进行，原隔离夹具不能替代；待云有准确锁包与真实私有虚拟显示等前置条件，再按 72c 原 held-correction 单次合成测试。P8 不替换原 P7，未改变本轮用户工作台或连续语音实际状态。
