# Linux 语音联调：可复用的公开依赖缓存（非安装包/权限授权）

用于准备一次明确本机麦克风申请的联调。Ubuntu 24.04 amd64 / 系统 Python 3.12.3；原系统 GTK/Pillow/ALSA 等可用，但未安装 PortAudio、JACK、六个 Python wheel。独立缓存总磁盘占用 **140419072 B（约134 MiB）**，目录权限 0700，位置 `$HOME/.cache/kouwen-qa-voice`（仓库外），只在经过用户授权的 Linux 测试机准备。此项没有改主机系统包、权限、默认录音设备、全局 Python、shell 配置或项目目录；不存任何用户录音/转写、屏幕、Key 或个人内容。

## 已固定与核验的官方来源

Ubuntu 原已签索引限定 noble amd64，`apt-get download`（禁不认证/不安全索引），摘要匹配后 `dpkg-deb -x` 到该缓存 `native/`，不是安装：
- libportaudio2 19.6.0-1.2build3（67896 B）：bb4f406736fbb213e905229452261ca8ccf47b678febfeb4ebf53a56088fc159
- libjack-jackd2-0 1.9.21~dfsg-3ubuntu3（288676 B）：4fc5f4d0fbf2602df59bbed3ea504742bdcc7f899d7b32f6b2fd446ceb1fdf7d

官方 PyPI 固定发行 JSON（所有文件均非 yanked）+ HTTPS 下载逐文件大小、SHA-256 校验后在专用 `python/` 解包；不运行安装脚本：
| 包（Ubuntu x64 / CPython 3.12） | bytes | SHA-256 |
| --- | ---: | --- |
| sherpa-onnx 2.0.4 manylinux2014 | 5154874 | 7b36dccf08068325026bd5424213c531620a2439b0e3486d8846e21a024d7210 |
| sherpa-onnx-core 2.0.4 manylinux2014 | 11797675 | 085a997fd0d12f1b0dcc98c72dfeed8127be31d88399fb28122c524cb4585698 |
| numpy 2.3.5 manylinux_2_27/28 | 16606086 | 0d8163f43acde9a73c2a33605353a4f1bc4798745a8b1d73183b28e5b435ae28 |
| sounddevice 0.5.6 py3-none-any | 32793 | de099612311ad81e55d31ccbd83f43ea6bf4d87b48f9b6ea55a1fbcde0eee4e0 |
| cffi 2.1.1 manylinux2014 | 221822 | c1453022f490d2459a11819d83ad1d586e9ff65a12ac3e705ffebd46d3685dcf |
| pycparser 3.12 py3-none-any | 62600 | a076f3f489b39b43ed13563a1dafe42447445bec2e294154ec5c57fcdda4c85e |

固定 [官方模型 release](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-streaming-zipformer-small-ctc-zh-int8-2025-04-01.tar.bz2)（21264113 B）: b3b309f7ce4a737195fcc6963ea19b0653a7d3401580af5ae0d3e284cbb71f0b。仅提取 `model/` 下四项：
- model.int8.onnx（26342340 B）：68c9c943840f7d9cf3e8a4970ba50f404feb5277f611fa82b7e72267786fa84a
- tokens.txt（13366 B）：6fed8c6c248516f38e7faa19404b57413e8ce259f1cbc1fa4aebc86eac32fdfd
- test_wavs/0.wav（179646 B）：668bf8df51a10027b84d5d8816a1ce11ae93545538dc05cfe2aa6811d399c250
- test_wavs/1.wav（164976 B）：30edbabea84ca4c076f5b43bb44495f436f6711319c32a200d3fc5c67c1fee1d

模型权利/公开样音限制仍见原 `docs/experiments/PREP-2.3-TIMED-POINT-SPEECH-20261224.md`，不是重新分发资产。原压缩下载在逐一验证提取之后仅删除本次专属临时文件。专用 `PUBLIC-ASSETS.json` 记录原下载 URL/大小/摘要、以及 997 份实际展开文件或同缓存内相对符号链接的校验，最终 SHA-256 **69f7928100484562c7e747d3b3d52e514514ee97de2f9cfe21b3b75c586af3e5**。复用前可按清单逐文件校验，若目录非准确 owner+0700、外来文件、错包或摘要不符，停止而非覆盖。不得把模型/缓存提交到 Git。

## 只读验收与真实启麦前置

- 首次 archive member 路径多 `./` 导致提取未开始；所有下载摘要均正确，重新核验后只提四项成功（未重下/扩范围）。
- 核验实际六包版本/导入 sherpa、numpy、cffi、pycparser、GI/PIL、`_sounddevice.ffi` 通过；没有实际 import sounddevice。其锁版源码尾部 `_initialize()` 会调用 `Pa_Initialize`（可能探测实际设备），提前 import 不安全。
- 真实官方 0.wav 最终离线识别非空 27 字；本次真实 CPU 预热 2396ms、解码 474ms；未显示或保存转写。没有真人麦/录音/在线服务。
- 本机 `libportaudio.so.2` 及 JACK/ALSA ELF 依赖可找到，`ctypes.CDLL` 与 CFFI 字段加载成功。原 `find_library()` 只读沙盒缺临时目录，随后在实际允许的私有进程发现无非版本化 loader alias；只在缓存 native 路径内添加 `libportaudio.so -> libportaudio.so.2`（官方库字节不变），再验证 `ctypes.util.find_library("portaudio") == "libportaudio.so.2"` 及 CFFI dlopen 符号成功。**均未调用 Pa_Initialize、查询或开启音频设备**。
- 真实联调使用原明确按钮/授权界面，由用户本人首次启麦并讲话；不能在预热或启动时就 import sounddevice、探测/开启设备。未知初始化/释放必须失败关闭，不能改系统或开另一设备规避。原采样时间/身份及完整原生闭环仍需真验。本记录只是依赖准备。

## 私有进程复用与移除

```sh
cache="$HOME/.cache/kouwen-qa-voice"
# 用已验证的确切候选 checkout、原独立 QA 入口；不要改全局环境。
PYTHONPATH="$cache/python:/path/to/verified/KouWen" \
LD_LIBRARY_PATH="$cache/native/usr/lib/x86_64-linux-gnu" \
XK_POINT_ASR_MODEL="$cache/model" PYTHONNOUSERSITE=1 \
/usr/bin/python3 -B <原QA入口>
```

替身 PortAudio 的私有 Xvfb 测试只需 Python/model 目录；不需加载真实设备库。原 live 入口必须明确支持仅用户本人批准后开启。Python 不写 pycache；验收环境与真实任务/日志/录音及 API 凭据分离。不在该缓存运行下载以外的无关项目。若用户要求移除，在原专属测试停止后确认确切路径是该用户 owner 的 0700 普通目录且不是链接，核 `PUBLIC-ASSETS.json` 摘要/内容，再仅移除这一目录（`rm -r -- "$HOME/.cache/kouwen-qa-voice"`；不得清其它缓存或文件）。原系统没有安装的新包，不需卸载/恢复系统设置。此次实际准备完成后无设备/测试窗口，并将本机交独立验证线。
