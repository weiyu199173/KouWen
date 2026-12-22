# G05/G01 · 桌宠可以停止当前只读试指同步

组合基线 `3e36dffb11cb1655b0dba4e9b6b86cc353d16a89`，其主线基础为 `5098c1dcd797168ecbe4d27cdfd3586b2a1062a6`。旧组合的 Host 能撤下只读候选，但测试直接发送 `/api/command` 的 Stop。使用实际面板时，无系统任务的「停止任务」禁用；即使观察页已打开同步并等回包，桌宠没有独立退出入口。旧版只给用户回时间轴主动关，或等源失焦/TTL。

## 实际使用与边界

在 Host 的 `--timeline` 路径开启「同步只读候选到桌宠」。桌宠一旦知道本机有唯一当前同步，不必已有候选就在面板显示「停止试指同步」。点击时本页同步隐藏此轮提示，封锁已排队的旧状态投影，并向同一认证环回 Host 发送当前同步代次；不发送系统任务命令。HTTP 确认只归当前停止；断线不说已停且不重试。真正的「停止任务」、拒绝授权与状态回执仍走原入口。

Host 同锁校验只读代次并撤回页面资格；待提交提议随之失效。此代次不含令牌、文字、候选内容、截图或授权，不能重新赋予资格。旧停止不能撤掉下一观察页 B。观察页利用已有时间轴轮询发现失效并清除，已观察到撤权时，不能接受先前才送到的开通 200。旧对话状态 GET 和迟到的停止结果也不能恢复 A 或影响新代次。观察端的消息受普通轮询和连接限制，非跨进程同步即时保证；若停止请求本身无法送达，保留原来 1.2 秒候选截止、宿主空闲期限与前端隐藏，不能报真实撤权成功。测试不代表真实浏览器前台、中断调度或系统权限。

## 复核入口

```sh
python3 -B -m unittest -v desktop.grounding.test_order_pet_preview desktop.test_timeline desktop.voice.test_partials
node --test desktop/qa/check_order_pet_preview.cjs desktop/pet/tests/order-demo-feedback.cjs desktop/pet/tests/test_timeline_resize_decode.cjs
```

Linux CPython 3.12、Node 24。真实 Host/HTTP、实际桌宠桥与内置观察页发布脚本，虚构数据、最小 DOM 与延迟应答替身。新增实测：等待提议时按钮可用、提议的旧 200 不再提交；可见 A 点停立即隐藏、旧 GET 和旧 Stop 200 不影响 B；开通 200 迟到而观察页先获撤权也不能复活。真实 Host 还证明 `scope A` 的 Stop 不撤销本机待授权任务，也不能撤掉随后开启的 `scope B`。旧组合因缺手动按钮在新用例中失败；候选 Python 19 通过、2 缺模型/官方音频跳过，Node 21/21。未连接真实设备、系统窗口、真人语音或外部服务。
