# 2.4 / 2.3 窄接缝：原指认两幅图的显式本机核对

基线 `487bfc8f914f78b1126972de94c1e65d42e63f4d`（已有真实锁SDK的严格双图QA）；此候选只准备原 PointTurn 的本地私页 review 对象和选图 helper。**未接入生产 Host/HTTP/原宠 UI 命令，也没有开双图外发。**

## 用户可见目标与边界

- 原指认的本机 composite（历史图仅加原红圈、当前图在右）沿原算法不变。现有 `PointTurn.frame()` 只保留经本机清洗的最大 240×160 小图，不新增原图/full-screen缓存。提取共享 `_point_pair()`，仍要求明确只读语段、一幅历史候选、当前新图、两端采样指针括住历史且轨迹无明显歧义。选出两个原已见证图后才各自重编码无元数据的 RGB PNG，逐角色固定 ordinal、SHA256 与像素图。两幅独立预览的实际像素与原 composite 左右完全对应；不允许从任意用户或SDK上传补出另一幅。
- `PointTurn.begin_pair_review` 最多一次，由原活跃私页 Host 持有的同一 task/turn 和进程内 page owner 调用；同任务修订、存活来源、原 presence/owner challenge、原期限（≤15s，不延长）每次读/选择前后复核。reviewId仅是本地一次性选择标识；明确 confirm_both 必须回显同一对 role/ordinal/摘要（拒绝 bool 整数别名），或显式 reject；否决、错角色/摘要、页面失去、源变化/新帧、撤回、到期和原 turn.close 不复活，释放 review 保存的图、nonce和摘要。另一页或同字段新任务无权读/决定。
- 本机确认只得到 `confirmed_local_only` 的进程内元数据，不返回接收方、传输能力、动作、授权凭据或新期限；本机文案明确“没有发送、模型调用或操作电脑”。这不是实际外部发送同意，也不改变原单图生产中继或 ScopeAccess 正式入口。不要把它与已完成的独立双图真实SDK QA混为新产品能力。

## 复测

```sh
python3 -B -m unittest -v desktop.dsh_visual.test_point_pair_review
python3 -B -m unittest -v desktop.dsh_visual.test_point_sources desktop.dsh_visual.test_point_voice desktop.qa.test_point_window_source
python3 -B -m desktop.qa.local_point_rehearsal --self-check
```

- 新原PointTurn专项 **9/9**：真实原控件源时序与 Capture/PointSpeechReader（脚本PCM、替身ASR），同一已观察两图/原 composite 实际像素/确切一次本地确认，拒绝/错页同字段任务/换角色/bool ordinal/新帧/源关闭/页面失联后返回/期限/缺指针。无实际设备或模型服务。
- 原点来源、原两私页修改后完整回归 27 项 **26通过、1跳过**；公开模型目录未在云本轮提供，固定公开真实ASR专项明确未跑，不算过。原始合成私页入口 self-check：既有板图渲染2、借用2、真实屏开0、系统输入租约0。最后微补仅新帧即刻清理与返回前复核，新专项9与原两条受影响 Host/两私页定向 **11/11**，不与前组相加作为旗舰进度。初期补丁撰写脚本曾因自身嵌套引号错误未改文件（未算候选），修正后以上实际源码通过。
- 真实公开音源ASR的独立原窗证据由语音路线单列；本轮没有重新打开用户机/语音资产/真实API、没有真实外发或成本。

## 下一接线（尚未做）

原 point runner 在 `result()` 后立即 `turn.close()`；历史图已清，绝不从旧 point_shown 恢复。只有同一活跃 Scope 的新私页明确本地双图核对路径才可在原 deadline 内使用该组件：沿原 task/revision/offerId、scopeId及 presence 挑战绑定真正 private page owner（进程内对象，不能由 HTTP ID重建），调用一次 begin_pair_review；私页仅显示独立两图与“确认这两幅/不确认”小控件；确认请求精确匹配 reviewId 和两个已呈图角色/ordinal/摘要，不携带图像。用户 gesture与 Host 私页关联必须由原入口另验。成功只显示本地核对，原 point scope 结束/撤回/改口/失联/到时立即关闭，无再次采集或延长 scope。若原15秒内无法充分核对，提示重新开始新指认，不跨已死的授权。只有负责人另授权的真实图像范围、接收者、留存费用及原生2.2验收通过后，方可讨论正式外发；本组件不授予它。合入仍应保持2.2红、2.3/2.4黄，R7不变。回退仅本窄改动，不能复生旧授权。
