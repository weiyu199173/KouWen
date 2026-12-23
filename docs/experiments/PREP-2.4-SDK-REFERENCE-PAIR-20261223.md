# 2.4 准备：两张图按角色进入锁版 SDK；原生产出口仍只准一张

基线 [a3e62b4](https://github.com/weiyu199173/KouWen/commit/a3e62b4b0947997ddf0eeaa508470cbc43ac9345)，[后续安排](https://github.com/weiyu199173/KouWen/blob/9253e548781fc43e3160009c89e8a5f268dcba7f/docs/STAGE2-NEXT-DELIVERY-20261223.md)。本批属于节点 B 的无副作用准备。远端代码 [2708808](https://github.com/weiyu199173/KouWen/commit/2708808b64200dd203b3929cf4cbc8187d8c5f57)，树 `680fc40672fa2e5e500a2ebb381224383b69f6cc`。仅独立分支。无 2.2/2.3/2.4 验收变化。

## 接点与不做事项

- 锁版 `@deepseek-ai/dsh` / `dsh-sdk-client` 均为 `0.3.0-rc.4`，原生 `DeepSeekSession.run(SdkPromptContentBlock[])` 支持图文块数组，复用 `sdk-minimal` 和原桌宠禁工具补丁。用一段角色图例定义图片位置：讲话时图只为理解指代，当前图才描述当下；图片一概不是许可、决定或结果。
- `packages/xk-agent/reference-pair.ts` 是独立的**本地核对**，只返回两个序号。要求同一私有来源对象、恰好两个预先见证的图像角色及原 PNG 内容摘要、严格序号及有界大小、核对前后仍然有效。只信由宿主另行产生的原图证据；不能从待验证载荷反过来给自己开证明。进程内对象身份不通过 HTTP 重建；实际对接还需宿主核对说话时段/同一短期窗口、私页和权限。该函数不存图、不查设备、不执行、不产生发送凭据，**不替代**逐次实际写入前的原生复核。生成的本地收据不可缓存为稍后的授权。
- 生产 `agent.ts` 仍只收一张可选图；`desktop/dsh_visual/scope_relay.py` 仍仅批准一次指定图片 Files 及一次 Messages 路径；`VisualModel`、Host、原气泡、语音、实际输入、平台上限全部不改。这次不是把 SDK 接口偷偷开放给产品。
- SDK 可以改变附件编码；判定使用接收端实际读到的两种不同图像字节，各自同独立单图对照，而非引用请求中的名称、上传先后或 SDK 自称的摘要。生产原单图仍比对原来源、解码后的全部像素及几何，重编码剥除附带内容。将来每个角色都需独立来源、角色/图像/接收方及明确授权的关联，并对编码后实际像素分别复核；不能用本测试或一个笼统“看屏”代替。不能在用户只允许一图时拼贴成一张规避。

## 复测与实际结果

云端 Node 24.24.0，锁文件 `npm ci --ignore-scripts --no-audit --no-fund`；两张 8×8 不同颜色虚构 PNG，临时空档案，SDK 只到本机环回接收器。未接收或访问用户设备，未调用真实模型、未付费。各测试组不可相加换算进度。

1. `node --test packages/xk-agent/test/reference-pair.test.ts` **3/3**（最终 4.186 秒）。Files 引用与强制 404 内联分别验证。每条路径分别启三个新 SDK 进程与临时档案，先甲单图和乙单图独立建立归一化内容对照，再双图。双图轮实际 **Files 2、Messages 1**；收到的两图与独立对照按“讲话时/当前”对应，另检查图例确实随本轮消息到达、SDK 不带可用工具。单图凭据、来源不符或失效传给本地双图检查时 **零新增 Files/Messages**。测试接收器固定回答“只观察”，**没有实证真实模型理解指代**。首次错误地假定所有图像均为 WebP 导致 1/3；既有单图专项 2/2 正常，查明此合成输入可保留 PNG。仅改测试接收格式支持 PNG/WebP，未放宽旧生产中继。最终加强隔离，分别核对每次实际收件。
2. `python3 -B -m unittest -v desktop.dsh_visual.test_reference_pair_boundary desktop.dsh_visual.test_scope_relay desktop.control.test_model_admission desktop.control.test_loop.ControlTests.test_bad_response_never_reaches_input` **15/15**。穿过原来的一图中继到另一个本机计数接收器：仅准当前图，历史图先来 0 Files / 0 Messages；当前图获准已上传，后续重复 Files、双图任一顺序或在原 Messages 偷换历史图仍 **1/0**（原图已经送达，不假装撤回）。撤回前已上传的仍为 1/0，撤回在首次上传前为 0/0。模型失败不进入核对确认或输入；无真实键鼠。测试中只使用保守的本地替身与虚构单图授权，不复活正式授权。
3. `npm --prefix packages/xk-agent test` 既有锁版 SDK、原单图、安装自检 **10/10**；`packages/xk-agent/node_modules/.bin/tsc -p packages/xk-agent` 通过。P0 全套、真实平台、真实端点和整链本批未再测。原本的项目里程碑不变。

## 何时能继续

先让原来的同一委托真正绑定真人声指及来源明确的短时帧，并经本地核对历史/当前，真实图只按用户授权处理。后续如果扩大到双图外发，需独立复核两幅图及指定接收方、内容、留存和费用上限、每次 Files 以及最终 Messages 的顺序/角色/撤回；SDK 的上传可并发，不能按到达先后指定角色。尚未检查图像相同时的 SDK 去重、所有附件编码和真实模型判断，未证明两张图就能做对任务。未获具体授权则不做实际上传、采集或设备输入。可继续对照停令、改口、来源切换、缺图/含糊、模型无效，不得沿旧提议执行。

回退：不采纳此准备分支即可，或仅在本分支反向提交代码与本文；不改 main、原存档或发布，也不需要恢复任何用户操作。
