# 可选语音 QA 锁（只装依赖，不开麦）

> 依赖与设备验证只证明其各自范围。已新增 44.1 kHz 严格本地语音时间数学（不扩指认 16/48 范围），实际本人设备依旧尚未通过；普通本地语音与跨模态动作时钟分开。参见 [主线实证](../../docs/PROJECT-STATUS.md)、[CORE R2](../../CORE.md#r2--实时感知和操作)，不要仅凭枚举或公开样音标真人通过。

这个锁只供专用普通用户环境的**源码 QA**。它不替换 [工程依赖](requirements.txt)，不由应用启动自动安装，不是签名安装包，不包含任何录音、Sherpa 权重、PortAudio 系统配置或权限设置。桌面主程序的 Qt、PyObjC 与系统编辑器依赖仍按 [原生 QA 说明](../native/README.md)独立验收。

## 目标及依赖

只选 CPython **3.12** 的以下三组官方 wheel：原生 Windows x64、macOS **14** 原生 Intel、macOS **14** 原生 Apple Silicon。现有源代码的三根依赖不改版；闭包为：

| 依赖 | 锁定 | 原因 |
|---|---|---|
| Sherpa Python 接口 | 2.0.4 | 现有 ASR/KWS 验证精确引擎版本；包声明 **sherpa-onnx-core==2.0.4** |
| Sherpa 原生 core | 2.0.4 | 对应平台的共享库 wheel；不是模型文件，也不是可以换代的 Python 接口 |
| NumPy | 2.3.5 | 项目直接锁定；sounddevice 只在请求其可选 **numpy** extra 时额外声明它 |
| sounddevice | 0.5.6 | 平台专用 wheel；METADATA 声明 **cffi** |
| CFFI | 2.1.1 | 固定 CPython 3.12 原生 wheel；METADATA 声明 **pycparser; implementation_name != "PyPy"** |
| pycparser | 3.12 | 适用上述 CPython marker，通用 Python wheel，无其它活动依赖 |

两种 Mac 架构选不同的 Sherpa、core、NumPy、CFFI wheel，只共享一份 sounddevice universal2；pycparser 三平台共享。NumPy 选用对应 **macosx_14_0** wheel，不能把它当作 macOS 12/13 的承诺。Windows wheel 没有精确 Windows 构建号标记；早于当前原生入口基线的 Win10、Server、Win32、Windows ARM、Rosetta、其它 Python ABI、其它 macOS 版本、Linux 都不靠这份锁取得验收。wheel 标签和元数据也不证明 DLL / dylib、VC 运行库、GPU、系统录音框架和默认设备实际可用。

官方发行文件：[Sherpa](https://pypi.org/project/sherpa-onnx/2.0.4/)、[Sherpa core](https://pypi.org/project/sherpa-onnx-core/2.0.4/)、[NumPy](https://pypi.org/project/numpy/2.3.5/)、[sounddevice](https://pypi.org/project/sounddevice/0.5.6/)、[CFFI](https://pypi.org/project/cffi/2.1.1/)、[pycparser](https://pypi.org/project/pycparser/3.12/)。

## 有授权的专用目标台：仅安装

在仓库根目录记录源代码 SHA、目标系统精确版本/架构和解释器完整补丁版本。单独建立新目录，不复用已有虚拟环境或日用账户；安装后也**不启动虚空叩问**。预检查只读取当前系统/进程，不检查或申请音频权限。失败就停，不能改系统权限、用变体轮子、退回源码编译或放行架构。

锁中的 PEP 508 marker 只是筛选：CPython 3.12 与目标 OS/架构名字。它不证明具体 OS 版本，不能区分相同内核的 Windows Server，也不能看穿 ARM 上的 x64 模拟或 Apple Silicon 上的 Rosetta。Windows 1803、Windows Server 或 macOS 13/15 即使匹配标签，仍必须由下面的检查拒绝。必须先执行下面的原生 QA 前置检查，禁止依赖 marker 或 pip 的退出码独立判断；在不匹配的环境里 pip 可能跳过全部六包仍返回 0，不能记录为安装成功。

### Windows x64，PowerShell

    py -3.12 -m venv .qa-voice-venv
    if ($LASTEXITCODE -ne 0) { exit 2 }
    $QA = ".\.qa-voice-venv\Scripts\python.exe"
    & $QA -c "import sys; from desktop.native.qa_platform import platform_facts; f=platform_facts(); v=tuple(map(int,f['version'].split('.'))); print(sys.version.split()[0],f['cell'],f['version']); sys.exit(0 if sys.implementation.name=='cpython' and sys.version_info[:2]==(3,12) and len(v)==3 and v[:2]==(10,0) and v[2]>=17763 and f['cell'].startswith(('windows10-','windows11-')) and f['architecture']=='amd64' else 2)"
    if ($LASTEXITCODE -ne 0) { exit 2 }
    & $QA -I -m pip --isolated --require-virtualenv --disable-pip-version-check install --index-url https://pypi.org/simple --only-binary=:all: --require-hashes --report .qa-voice-venv/install-report.json -r desktop/voice/requirements-qa.lock
    if ($LASTEXITCODE -ne 0) { exit 2 }
    & $QA -I -m pip --isolated --disable-pip-version-check check
    if ($LASTEXITCODE -ne 0) { exit 2 }

### macOS 14，Intel / Apple Silicon 分开记录

    python3.12 -m venv .qa-voice-venv || exit 2
    QA=.qa-voice-venv/bin/python
    "$QA" -c "import platform,sys; from desktop.native.qa_platform import platform_facts; f=platform_facts(); print(sys.version.split()[0],f['cell'],f['version']); sys.exit(0 if sys.implementation.name=='cpython' and sys.version_info[:2]==(3,12) and f['cell'].startswith('macos14-') and platform.mac_ver()[0].split('.')[0]=='14' and platform.machine().lower()==f['architecture'] else 2)" || exit 2
    "$QA" -I -m pip --isolated --require-virtualenv --disable-pip-version-check install --index-url https://pypi.org/simple --only-binary=:all: --require-hashes --report .qa-voice-venv/install-report.json -r desktop/voice/requirements-qa.lock || exit 2
    "$QA" -I -m pip --isolated --disable-pip-version-check check || exit 2

## 不触碰录音设备的核对

将下面命令开头的 `python` 换成上面虚拟环境中的解释器（PowerShell 用 `& $QA`；macOS 用 `"$QA"`）。只读已装包的 `.dist-info`，不载入任何音频或原生扩展：

    python -I -c "from importlib.metadata import version; import sys; expected={'sherpa-onnx':'2.0.4','sherpa-onnx-core':'2.0.4','numpy':'2.3.5','sounddevice':'0.5.6','cffi':'2.1.1','pycparser':'3.12'}; actual={p:version(p) for p in expected}; print(actual); sys.exit(actual != expected)"

比对本地 `install-report.json` 的六个官方文件名和下载 SHA-256，文件名应与锁中该目标的注释相同；保留版本和结果即可，不需要发送报告，不记录用户名或用户目录。Mac 两架构均确认系统为 macOS 14，再核对 NumPy 文件名为相应的 macosx_14_0 目标，不通过环境变量改写部署目标。因此没有校验旧 macOS 或本机 DLL/系统录音链。不要通过 `import sounddevice`、查询设备、打开流或执行主程序来代替这个核对。不启动本机模型，不读语音数据，不请求权限。稍后的真实语音工程启用只能显式选择已经独立核验的本机模型目录，不自动下载，不上传真实音频进行此安装验证。提示“元数据安装完成”也不等于“可录音、语音已接通”。后续只有获准的对应 Win/Mac 设备能分别验真实加载、授权、PortAudio 驱动、16/48 kHz 时间证据、普通话唤醒与断句、静音后硬件释放，并且仍需在同一桌面入口完成真实测试。

## 已有离线 wheelhouse：可只做读校验

在仓库根目录按[原生 QA 核对说明](../native/README.md#断网验收准备核对已有-wheelhouse)运行 `scripts/check_qa_wheelhouse.py`，并加 `--with-voice`。它在同一次核对中检查原生锁和语音锁的六个额外 wheel，不执行 wheel、不安装也不请求录音权限。只记录与目标匹配的文件和 SHA-256；真实装包与设备验收仍须在授权目标台分别完成。

## 可重复审计

只读取 PyPI 的精确版本 JSON（`https://pypi.org/pypi/<name>/<version>/json`）和入选文件的官方 `.whl.metadata` 侧车。每个 wheel 的文件名与 `digests.sha256` 列在 [锁文件](requirements-qa.lock)；侧车本身应逐个匹配所选文件的 `core-metadata.sha256`。使用 Python 包装器标签与 PEP 508 marker 分别求三套 CPython 3.12 闭包，不请求任何 extras。审计只验证官方索引记录、实际收到的侧车内容和锁可解析；以后由授权目标机的 pip 校验实际下载 wheel 的完整内容。哈希固定来源，不等于分发许可证或安全审计。


本次只读审计：检查 15 个官方发行文件的元数据及侧车哈希，三套目标各 6 个包；通过真实 pip requirements 解析器、13 个 marker 模拟及 12 个现有 QA 分类逻辑的纯模拟（含 Server 与 Windows 1803 拒绝）。未运行目标机的 pip install/check，未安装或加载任何 wheel，未申请麦克风权限或打开设备；这些工作必须在获准的目标机另行执行。macOS 产品目标仍为 14+，这里的安装/验收说明只覆盖具体的 macOS 14 验收格。
