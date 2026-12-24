# 原官方工作台一次性导航合同（未接入口）
 
基线70ba59581c4458c0fdda1f21121cd0f0ec03f640。官方锁源码22a53e17f6b4c38096bfa655da76c46f2f9887b3，MIT。复用原官方Web工作台，不另做UI。依据：
 
- [Connection Host/Client通道](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/client/connection/src/rpc.ts#L125-L134) 实际受信RPC handler取得carrier实际admitted Peer；[同原通道登记](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/client/connection/src/rpc.ts#L175-L187) 及 [Client call](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/client/connection/src/rpc.ts#L259-L274) 均已有。官方 [RPC Host implementation](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/client/connection/src/rpc-host.ts#L189-L210) 以required auth注册通道，但**不会自动附加RemoteAccess业务校验**。须由实际受信本机入口登记专属Peer，不接受首次客户端自报、不传owner token给小球。
- [真实Client导航](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/client/ui-workspace/src/client/navigation.ts#L309-L311) 调用 `ctx.uiWorkspace.openSession`，保留原会话引用后换选主Conversation；不是创建/发送。原 `ctx.sessions.list`、`ctx.workspaces.list`、`ctx.remoteAccess.source` 与 [Connection generation](https://github.com/deepseek-ai/deepseek-harness/blob/22a53e17f6b4c38096bfa655da76c46f2f9887b3/packages/client/connection/src/client/index.ts#L62-L67) 用于拒旧/未知。原官方视图加载可能激活以前的持久Session，实际产品还须独立任务/队列/出站veto；不能凭导航认已准操作。
 
**仅0默认caller、无依赖新装的独立JS合同**。Host从未来实际可信调用获取同runtime/同Peer、exact本机task、revision、turn、selection、gesture且不可变的原真实returnedSessionId映射；代码只接受同一真实事实读回identity，不能证明一个合成对象具有真实身份。一次短5秒的导航票（仅用于导航，不是音频/任务期限）：take无任意参数，只有opaque票；claim只接受同一票、同Peer、本机当前事实/截止复核成功后一次返回SessionId；拒错Peer/旧票/超时/重放/同事实复活/断连/任意其他endpoint。新Native选择不续旧票，取消/Peer结束退役。Client只显式调用，原Connection generation连续且原本地Session当前已知/未归档、有原读权，再调用原openSession；不调用模型、工具、create、prompt、keyboard/mouse、网络真服务。无自动轮询、无默认导航、无实际父权限或实际客户端装载。
 
实际Node24.24.0:

```
node --test packages/xk-agent/experiments/official-workbench-navigation/navigation.test.mjs
```
6/6（225.7ms），真实JS路径及**合成**原RPC形状/Peer/Client service替身，未运行官方runtime/UI；正同ID一次、错owner/Peer/任意SessionId/prompt、改口旧票/撤回/ABA、deadline/断连、跨generation迟到、未知/归档/读权/关闭均验证。未证明真实native手势、原真实会话映射、真实Peer登记/凭据、官方built client plugin加载、或可见页面瞬时原子性。远端Host通过claim与客户端实际openSession仍有不可消除的传输时间差，生产须真实同一专属UI/连接/撤回边界、独立原DSH权限门，显示成功需真正页面确认，不能自动重送未知票。
 
下一步待A唯一官方Web runtime fixture实际成功后复用官方client插件manifest dsh.client/platform web、./client built bundle及可信本机导航信号。本人最新指示优先成熟官方/生态桌宠与同工作台复用；不因此另开模型/进程/实际设备。
