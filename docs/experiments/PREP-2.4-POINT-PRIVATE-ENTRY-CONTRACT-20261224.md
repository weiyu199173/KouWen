# 原指认私页双图本机核对：最小入口接线契约（待实施）

技术基线：当前主线 487bfc8，本地 review 组件 44f6e0d 待根整合 C 语音主线后合入。不增加 ScopeAccess.modes、不使用 PairRelay 发送、不改 R7 或 2.2 红灯，不接真实设备/模型/费用。

## 用户路径
原“指给你看，只核对测试窗，不点击”默认路径完全不变（原授权、composite、point_shown）。只有原 point 私页单独点“指给你看 · 双图本机核对”（原详情小按钮，无新面板）才请求额外本地核对。用户仍先批准原 point 范围；收到同一语段两个现有清洗缩略图，分别“讲话时（仅理解指代）/当前画面”，选择“本机确认这两幅图”或“不确认”。明确没有外发、模型调用或电脑操作。确认只显示本机核对，不伪装成模型理解或完成。原15秒倒计时不变，不能从旧 point_shown 复活；到期/改口/来源改变/私页失联要重开新指认。

## 精确数据契约
原 dsh_scope_prepare 关联仍是 taskId/revision/offerId/mode; 仅 mode:'point' 可明确额外 pointReviewOptIn:true（普通 point 不携带字段，其他模式或非严格 true 值拒绝）。Host 在原 Scope 内记录 bool 和非序列化 owner object，只映射自已核验原 attempt/selection/page，不从 HTTP ID重建可信 origin。Scope.mode仍point，recipient=null，routePaths=[].

私有 dsh_scope_read 须 exact taskId/revision/offerId/scopeId 且活跃原 owner。只在 phase=point_review 返回 pointReview={taskId,revision,status:'offered',reviewId:<32hex>,notice:'仅在本机核对这两幅画面。没有发送、模型调用或操作电脑。',images:[{role:'speaking',ordinal:4,label:'讲话时（仅用于理解指代）',width:80,height:40,sha256:<64hex>,image:<bounded PNG dataURI>},{role:'current',ordinal:7,label:'当前画面',width:80,height:40,sha256:<64hex>,image:<bounded PNG dataURI>}]}. 两图符合角色、递增一级序号、各自摘要且限原尺寸。没有 scopeId 的旧公共简报仍仅返回 phase/uncertainInput/image:null/actionId:null，无 pointReview/nonce/pixels。

新精确命令（只原 point scope）：
```json
{"kind":"dsh_scope_pair_decide","taskId":"fictional-task","revision":1,"offerId":"<existing32hex>","scopeId":"<existing32hex>","reviewId":"<32hex>","choice":"confirm_both","selection":[{"role":"speaking","ordinal":4,"sha256":"<64hex>"},{"role":"current","ordinal":7,"sha256":"<64hex>"}]}
```
拒绝则 choice:'reject', selection:[]。仅这两种选择；ordinal 严格 int 非 bool，摘要64小写hex。Host 不接受图像/第三块/任意新增范围。命令成功 ACK 只表示**已受理本机选择**，立即 poll，绝不能提前显示已确认。point_review_pending 禁选择模式切换；显示原控件“核对处理中”，清临时图。最终经同 owner 复核后可为 point_shown + 封闭 localReviewOutcome:'confirmed_local_only'，无 reviewId 或新 grant；同两幅图原 composite 可沿旧本机作用域显示，不把 local receipt 写成任务完成或模型成功。拒绝/超时/失联/未知/来源变后不留图、不重发。普通 point 原 UI 不变。

## 异步和授权边界
- 关键事实：pet_scope.operate 内 present() 等待独立1.25s私页挑战，dsh_scope_read 回 presenceId 后页面才能应答。绝不能在同一 HTTP handler 或 h.lock 持有时等待 present()；PointTurn._check 在自身锁下只用不持 Host 锁的 current()。
- 组件把 producer liveness（turn.available + 固定 owner/current + 原截止）与 fresh present() 分开。私页首次公布卡和真实 confirm 决定各一次 fresh challenge，由原 operate 工作线程在 h.lock 外完成。反复读/图片摘要/receipt投影只用 producer liveness/source equality，不能 N 次消耗1.25s往返。不得改变原 challenge 时限或把 heartbeat 本身作批准。
- 原 point worker 仍在既定 active_until 内，8秒收集上限不变。若 opt-in 且语段成功，从同一 live PointTurn begin_pair_review 一次；worker 在 h.lock 外准备合法卡与 fresh challenge，回锁时确认 exact a/s/selection/turn、原期限。Scope.detail 只读已准备、仍活跃的不可变私有卡（不调用 source/present，不返回没有 scope 证明的数据）；source 更新/turn.close 即清图，下一读/决定拒绝旧卡，worker 同时清缓存。无额外采集或延长。
- dsh_scope_pair_decide 原同步入口只检查已核验私页、严格 payload、当前 phase、一次 reviewId，将一个不可重放选择置 pending 并 signal，立即 ACK；worker 在 h.lock 外对 confirm 单独 challenge，在原活跃范围复核 source/roles/order/hash。UI ACK 后即刻 pollScope(true) 服务 fresh challenge。回锁再查 same a/s；失败或旧即退役，不产生真实SDK调用。拒绝可直接停止，无等待授予。
- Scope.retire/clear_media 清缓存卡、pending、signal、review.close/turn.close；page_until 失联监控相位增加 point_review/point_review_pending，原1.5s页面时限和原15s point截止不变。非 opt-in point 原完成即 close；绝不为了 UI 等到原期限之后或在旧 point_shown 重用已清图。
- UI只在现有 dsh-scope 内两紧凑小图/标准确认拒绝按钮。沿既有 trusted pointerdown/keydown/click 绑定 id/scope/permissionEpoch/exact reviewId+角色摘要，拒绝无可信手势、hidden、epoch变、卡替换。leaveDshPreview/expiry/lostScope 清 img.src和按钮。未获同scope最终状态不显示 confirmed。

可能文件：desktop/dsh_visual/pet_scope.py、当前私有命令入口 allowlist、desktop/pet/web/task-review.js/index.html、必要小样式；可将角色解析/按钮选择提独立 point-pair-review.js，Host仍只绑定原控件和原私页。不动独立气泡、主视觉、Team/voice 主任务；A确认未改pet_scope/task-review，index.html仅任务列表标题，根协调切入。

## 最低有界实证
1. 复用原 PointHost 已批准脚本声源/两板图、原两私页真实HTTP。普通 point仍原composite无额外确认；显式opt-in的point_review同task/rev/original owner，两个role与来源ordinal，图与原 composite 左右逐像素对应。另一页只有无复原信息phase；真实新屏开0、model/Files/Messages0、系统输入0。
2. 原 trusted gesture测试到 dsh_scope_pair_decide，ACK只受理，worker fresh challenge后同scope终态 confirmed_local_only；另一页不能答/确认；拒绝清图，再次reviewId拒绝。测试手势不是真人验收。
3. 一组有限反例：交换角色/改摘要/bool/缺图/旧scope/用户改口/新frame/离页/到期；实际传输和输入计数仍0；确认ACK后故意不答fresh challenge，原1.25s内真实失败并清牌。首轮失败保留，不用补跑抵消；重新开始必须新指认，原期限不延长。
4. 原 PointHost两私页、PointSpeechReader撤回、原 scope browser input/send单图门、原任务详情切页与compact UI。代码完成再协调一次原生虚构板图与本机确认可见；实机不可用明确未验。真人声源/真实2.2/真实接收者另需独立许可，不增加压力矩阵。

## 独立适配器已完成（新基线 e50d4c3604675b63a63ab28a6bfd69b4986ad5ca）

`desktop/pet/web/point-pair-review.js` 不主动找页面外元素、不发 HTTP、不保存任何媒体、不调用模型、不授权。原 task-review 将来传入既有详情小区的两图/两标签/确认拒绝按钮、current context（active/visible/owned/owner/epoch/bound/scope/busy）与原私有 submit callback。模块严格投影同 task/rev、point_review、recipient=null/routePaths=[]、remainingMs≤15000，exact two roles/strict ordinal/hash/dimensions/data PNG。用户确认前，浏览器本机 WebCrypto 对实际准备显示的数据字节计算 SHA-256，并检查两个原 img 的 src、已成功加载/实际尺寸与所示摘要全部匹配；无法计算摘要或加载图时不放行确认，但保留拒绝。无网络 hash。手势必须可信 pointerdown 或非重复键后同一个 owner/epoch/卡片点击；拒绝未经准备的 click、错 pointerId、换源像素/摘要或实际 img 被换。提交只回 scopeId/reviewId/choice/角色序号摘要数组，不带图片、offerId或任何新许可；Host 已有调用者才绑定原 offer 并服务实际 challenge。选择即清图片并消费 reviewId，迟到同卡不能再次发；页面/owner/epoch退役清图。模块没有宣称成功或最终状态。

`node --test desktop/pet/tests/test_point_pair_review_adapter.cjs` 最终 **9/9**（0.113s初版7项，最终0.177s）。使用实际 Node WebCrypto、模拟 DOM 节点和模拟可信输入验证本地摘要/已加载图/来源、错误类型和摘要、真实图片元素被换、拒绝、一次选择、切页/epoch/键重复、错pointerId、迟到同卡不复活。工程模拟事件不是真人点击，尚未接入实际原页面；实际 WebKit crypto.subtle 可用性也须私页原生实测，失败只允许拒绝。未改 A/C Host、旧HTML/CSS、ScopeAccess 或生产外发。2.2仍红，2.3/2.4黄。

## Fresh challenge 最小 worker 接缝（已完成，仍未接 Host）

在同一现行 review 组件仅分离 producer liveness/source equality 与原 present()。原 runner worker 初次准备私页卡仅一次 fresh challenge，此后相同卡重复读不再挑战；锁内仅投影 veto `projection_live()`（不调用 Host/源、不等待、不是授权）。用户确认一次性预先消费选择、状态 deciding 后工作线程仅一次 fresh challenge；等待期间任何重复选择/图投影均拒，源退休或截止后不可复活，最终再次核对同一组摘要。拒绝直接收尾不等待新 challenge。已核实 receipt读取不再挑战。保持原1.25秒 challenge/15秒范围及原 present() 真实私页归属，不更换 owner检查。Host 接线仍须缓存已准备的卡、异步等待，HTTP不得调用任何阻塞组件。

`python3 -B -m unittest -v desktop.dsh_visual.test_point_pair_review` 最终 **12/12（0.332s）**，原9项 + 精确第一次/确认仅两次真实调用原present接口、重复卡/receipt无新challenge，并发选择/源退役无法复活、拒绝不等待；此处 challenge 回答为工程替身，实际原私页挑战由下一步 Host 连接现场另验。隐藏详细控件已可准备（2个缩略图、标准按钮，默认隐藏且不加载媒体/不连接任何 Host命令）；未启用生产 HTML 脚本或服务路径，不改现有实际指认体验。
