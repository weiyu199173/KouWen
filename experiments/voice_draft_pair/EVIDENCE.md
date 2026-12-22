# G07 · 同一采集代中的 Host 草稿与语音状态

基线 main e56d874600a183a81d4884b2e1f1d7ddb839284d；回归证据与 PCM/桌宠夹具来自 52f54075abc1e259612cb2e7b3a8d59609f25688。两处生产文件借用现有单次许可，不启用麦克风、不改任何授权、不发出动作、不改 900 ms 分段。Linux x86-64，CPython 3.12.16、Node.js 24.24.0。

## 可复验入口

在本候选工作树根运行。不需要安装设备、模型或联网。下例只要求本地 Git 已拥有两个固定提交，不会自行获取缺失资料。若本机用部分克隆，缺失对象时请先单独准备再做离线验收。

    export GIT_NO_LAZY_FETCH=1 GIT_ALLOW_PROTOCOL= GIT_TERMINAL_PROMPT=0
    temp="$(mktemp -d)"
    broken=e56d874600a183a81d4884b2e1f1d7ddb839284d
    qa=52f54075abc1e259612cb2e7b3a8d59609f25688
    mkdir -p "$temp/ref" "$temp/base"
    for f in source-blobs.txt run_pause_qa.py pet_fixture.cjs; do
      git --no-replace-objects cat-file blob "$qa:experiments/mandarin_pause_snapshot/$f" > "$temp/ref/$f" || exit
    done
    while read -r hash name; do
      mkdir -p "$temp/base/$(dirname "$name")" || exit
      git --no-replace-objects cat-file blob "$broken:$name" > "$temp/base/$name" || exit
    done < "$temp/ref/source-blobs.txt"
    for mode in original capture-only candidate; do
      python3 -I -B experiments/voice_draft_pair/probe_snapshot_pair.py \
        --mode "$mode" --baseline-source "$temp/base" --reference-fixture "$temp/ref" || exit
    done

已有按关键字导出的本地文件时也可直接传入以上两个目录；路径必须是普通文件且 Git blob 完全一致。候选工作树默认为本脚本所在仓库，可显式指定 --candidate-root。--case race 或 --case same 可单跑主要反例。候选只从当前工作树拿两处验证过的生产文件，其余文件和发布夹具固定、不复制进本分支，测试只在私有临时目录加载。

## 机制

- 被动识别在原有同步、单次消费的许可检查下提交；新进程内的标记仅表示此次被 Host 验证和接纳的草稿，不是许可主体。Host 与私有草稿同锁存标记；VoiceController 只有在该次 sink 返回真且原许可确已被调用并接受后，才保留同一标记供显示校验。标记不进 HTTP、Timeline、回执或数据库。旧的无绑定草稿不能借另一个草稿的成功提示。
- 读取顺序为 Host 既有锁记下草稿引用/标记与 controller，再释放；不等待取得 Voice 锁，采样成功才不等待地复核 Host 引用/标记，两个锁不嵌套，不重试、不等 ASR/驱动。两次 Host 样本吻合且 Voice 的成功标记相同才能显示“已生成”；已领取/不绑定则只抑制成功提示，保留实际麦克风状态。这不是 Host 所有状态或客户端送达的全局原子快照。
- 锁忙或样本冲突时，HTTP 200 里一起省略 voice、voiceDraft； stock pet.js 保留上次已经收到的显示，而不是清除或伪装成已关麦/未配置。连续省略时旧草稿卡可能依然可点击；Host 只有当前精确 ID 才接受领取。如果旧草稿已被 B 替换，真实旧卡点击是 409、输入框不回填；下一次完整轮询显示 B。新打开还没收到任何语音状态的客户端只有原有的配置查询动作，不会发开麦请求。没有改变无麦克风或已配置未打开的普通冷启动。
- 正式状态仍只是授权 Host 对当前显示的证据，不新增「本段未加入」提示。部分稿仍不落草稿；待命独立语音不合并。历史 HTTP 响应已经带往客户端就不能撤回，不以此方案声称解决跨页 ACK、掉线、跨应用或系统验收。

## 对照与界限

主线旧 HTTP GET 在已复制 A、尚未读取 Voice 时暂停；在同一明确开麦的控制代内，真实 Capture/VAD 解码另一轮 B，Host 真正接纳。旧 GET 仍带 A 却带 B 的成功状态。仅核对采集代的故意失败版本结果相同，即便两草稿正文完全相同但 ID 不同。候选省略交错读的两字段，稳定的 A/B 正例保留；真正语音终稿、回执和握手均由产品代码产生，闸门仅安排时序。

其他场景使用完全无外部效果的夹具：Host 尚未接纳、许可没消费、同文本无绑定、换 VoiceController、关闭驱动未释放与释放确认、旧采集代 409、冷启动、刷新旧页、持锁/阻塞的 ASR/设备时钟及反复投影省略。本地 Node 驱动未改的 pet.js/bridge.js，实际 Handler 授权与候选状态路径；无真机渲染、麦克风、模型服务、系统任务、发送或应用写入。G01 观察器 ff11eba 记录采集生命周期但不能替代 Host 采纳；G07 179937e 和 5fa42fd 的原有到期/二次开麦边界保持不变。

独立重跑：候选 13 场通过；原版 3 个已记录的对照行为通过（包含复现混配），仅采集控制代对照 2 场均复现混配。原版夹具和候选在同型号模拟输入下都没有自动发送、任务或执行。受测的是固定 Linux 工程软件链，不是安装包或真机验收。
