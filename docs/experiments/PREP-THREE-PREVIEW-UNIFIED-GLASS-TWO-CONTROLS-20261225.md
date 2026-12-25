# 本人初见后：原生只读外观试验同材质与两入口（独立窄片）

实际本人看过 **27920fa23e8329f38cf540852d22036ace214cc2 / tree3074a858402aad632bc821b34137ff4ab10068c7** 原生球/输入框。其反馈：上下样式明显不同（乳白偏实灰输入，旧提示泡深蓝）。又明确工作台按钮不需要，原官方DSH本身就是工作台。本人另拒当前球细节与尺寸；后续单独球体研究，不在本片假称球审美通过。

- 实际源码原实验共材质只覆盖content-only泡、圆珠和输入；原 notice 进入 #voice-card.pet-mini-glass，漏用新token被既有night深蓝材质接管。且此前渐层alpha叠在.72填充会显得偏实体。当前唯一token --preview-surface = 同 .60半透明乳白本底 + 更低alpha左上润白/暖底高光渐层。双细内外白暖边和柔底影；原泡（含实际voice-card）、圆珠及输入**完全同一背景/边界/阴影**，深灰正文一致、placeholder与disabled箭头可读，覆盖原dark/night差异，不再把输入叠成厚灰板。禁backdrop-filter、无截图复刻、系统强制颜色/减少透明度保护保留。此为透明材质模拟，不冒真实Apple折射。
- 只读preview Handler另提供实际原pet.js的精确小变体：工作台兼容DOM节点始终hidden/disabled/aria-hidden、CSS display:none且pointer-events:none；原native hit区域按.hidden跳过，无占位/无真实任务键；直接调用、原Tasks/Detail入口或plain泡点击都不再产生手动切换提示/伪动作。保留两个视觉入口（麦/键盘），麦在纯外观试验中无操作或冗余长提示，键盘占位“输入内容”、实际Send禁用，原独立服务器业务POST硬拒仍在。没有假任务/手动切换泡；原有明确玻璃材质样例仍可看。
- 原普通Host真实工作台和真实原pet.js未改。用户已明确下一生产版取消该入口，后续主控需在实际普通模式配置隐藏或移除相应按钮及原showMode/inspectCard/onclick手动切换路径，连同原native hit测量与旧Task QA隔离更新；不能只改CSS却留点击区域，不能删官DSH工作台、原任务状态或原官任务回执。不在本视觉候选擅改其他平台/授权。

定向原真实QA-served DOM+source fixture node --test desktop/pet/tests/test_three_preview_glass.cjs **2/2** .511s；实际preview Python原测试 python3 -B -m unittest desktop.qa.test_native_three_orb_preview -v **3通过、1 skip** .582s（云重建无已下载archive，已知官方精确锁不变，先前该archive实际4/4证据保留）。首独立source断言发现第三处plain泡click旧提示，已精确闭锁、最终无该旧字符串。普通production文件/球shader/几何/包版本/B测量器无任何变更。本人真实新版外观尚待看感，不称实际软硬件渲染已提升。
