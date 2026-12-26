# 普通语音连接取消崩溃窄修（2026-12-26）

父 ec55817e957f5d1d6cc04593e6382afbe63b113a。真实已安装版本报告语音连接错误后官桌面退出：KOUWEN_SPEECH_DENIED，speech-bridge.mjs:11:47 readAudio reject，经 AbortSignal/AbortController 至 socket error:29:38。只记录固定堆栈标识，无私有日志/正文/设备资料。

实际旧包 0.1.0-preview.11-recovery.1 SHA256 8eff0ec3db074db7282d7505e2f7155557f09159486b9e874fad6d29707c0a7d，离线原包直接解包测试。新测试以 Node 实际 net.Socket/真实数字127本机监听、1B writableHighWaterMark+cork 造成 ready 背压、自己服务端 TCP reset；仅将连接路径换成本机虚构 endpoint，因为云不允许原 AF_UNIX，未调用原账号/provider/硬件。Node v24.24.0 `--unhandled-rejections=strict` 旧包实际退出1，同 KOUWEN_SPEECH_DENIED line11:47→AbortSignal→Socket line29:38。不是猜测或单独模拟错误字符串。

原 readAudio promise 已安装 abort 监听，却在 ready write 等 drain 时未被任何 await/rejection handler 观察。真实 socket error 同步 abort，读 promise 先 reject，所属 async 函数只等待 drain，故未处理异常退出。

窄修：先构造 ready，读与延迟 ready 写以同一同步轮的 Promise.all 观察，写前仍核验 current；read 或 write/drain 任一拒绝均走原调用者的本次失败处理。没有全局 unhandledRejection handler、没有忽略无关异常、没有重发或放宽原输入/receipt条件。正常/预览共用该原语音通道；P7 源未改变。

新实际包 0.1.0-preview.11-abort.1，41983 bytes，SHA256 87dfe9f684647dcb79c567636167b544faa91ba58aac1331abcc29f442d858af，原19成员结构不变，实际严格模式三例：
1. 同实际背压+peer reset：进程0，abort=true/provider 0/final 0；
2. 完整虚构波形已到后实际 peer reset，迟到回调尝试提供文本：进程0，provider fixture 1/final 0；
3. 正常真实本机 socket 完整原签名 ready+最终 receipt：进程0，calls1/final1。
原 speech-preview.test.mjs 3/3，1 AF_UNIX 前置环境 skip。本人机真实官应用重新安装后还需验；本窄修不是新会话或原语音真实准确率验收，不改变配额、任务编排、视觉或其他功能。

复验（在隔离解包目录）：`node --unhandled-rejections=strict packages/dsh-ordinary/speech-abort-socket.test.mjs <unpacked-package> backpressure`（另运行 late / complete）。该 fixture 仅自己数字127临时服务器，无外连。
