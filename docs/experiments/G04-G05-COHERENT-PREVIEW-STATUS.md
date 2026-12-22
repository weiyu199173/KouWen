# G04/G05 · 来源撤权和候选状态来自同一次读

基线：待审分支 `adb1816e532c52485a3d0cb1525c96a74ac2139c`；核对远程 main `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。范围为第一核心只读候选链。

旧的 Host 快照先读取同步作用域，再读取语音代次和候选。两次读取之间，自有窗撤权或浏览器来源租期结束会使候选失效，但旧作用域仍出现在同一份状态里；桌宠会将它当成仍在同步并暂时保留该作用域的「停止同步」按钮。现在先读同一个语音代次，再从一次来源存活检查和时间采样共同得出两个字段。仍允许活跃来源未产生候选；不改变 Stop、语音代次、租期、数据范围、权限或规划可见性。响应采样后发生的撤权仍要等后续状态；这不保证跨进程即时更新。

- 实际 Host + 现有自有窗口见证夹具：同标题 A 关闭恰逢快照读语音代次，在同一份快照撤下旧作用域。B 单独明确读取，等待时允许活跃但无候选；确认后必须有新的作用域及版本。晚 A 再失效和旧作用域 Stop 不清理 B。
- 内置浏览器来源：相同边界到租期时限，不能保留已过期作用域；重新打开时必须为不同作用域。
- 两个新增固定输入用例在基线均失败，候选版均通过。相关 Python 65/65，真实本机 Host 与生产 JavaScript 的 Node 回归 3/3。后者只使用虚拟 DOM、合成候选/音频以及不执行操作的替身。在 Linux 无真实 Windows/Qt 原生窗口、麦克风、浏览器或系统写入。Qt 双窗 CLI 仍只显示自己的只读标签，不启动桌宠，不能当成双实际窗口到桌宠的整链验收。

```sh
python3 -B -m unittest desktop.smoke.test_qt_candidate_preview desktop.smoke.test_qt_owned_console \
  desktop.smoke.test_qt_owned_evidence desktop.grounding.test_order_pet_preview \
  desktop.grounding.test_plan_preview_fixture desktop.test_host
PYTHONDONTWRITEBYTECODE=1 node --test --test-name-pattern='owned native fixture on real Host|one real Host retires owned native evidence|ordinary console loss' desktop/qa/check_order_pet_preview.cjs
```

组合回归补记：原父分支的虚拟拒绝按钮仅提供 `isTrusted`，不符合已存在的审批手势事件接口，三个拒绝场景均失败（含父级共计 4 条失败）。仅把测试夹具恢复为同一指针的按下与点击，生产审批规则不变；三个拒绝场景及相邻子项合计 6/6。完整组合回归可运行 `node desktop/qa/check_order_pet_preview.cjs`。

主控独立复跑：Python 65/65；完整 Host + 生产 JS 回环套件 48/48。仍是替身屏幕、声音和界面，不代表目标系统验收。
