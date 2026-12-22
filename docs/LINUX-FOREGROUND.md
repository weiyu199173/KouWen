# Linux 前台队列与自有草稿核对

> 历史试验记录。当前 Host 已移除对应启动选项，不再按以下步骤执行。

从 `23bec4a` 到 `79db17a`。本轮新增六个分支，按提交和实际代码去重后合入两条开发线。

| 提交 | 处理与原因 |
|---|---|
| `45b5ed4`、`ba3ce1e` | 计算提案队列与自有草稿的初版。实现已包含于 `7b28dbd`，保留原分支供对照 |
| `7b28dbd`、`fec81d0` | 合入后者及其父提交。草稿与计算共用前台执行权，结果入库期间仍响应停止，换档后不把回执写到新档案 |
| `86d0d7d` | 停止与归档并行的早期方案。采用 `fec81d0` 的组合实现，保留原有并发测试并适配档案路径参数 |
| `4c1d33e` | 合入合成图只读核对面板与判定接口。解决 Host 构造参数冲突，增加仅处理三个内置样例的本地像素检测入口 |

## 用户能试什么

在项目根目录，按 [Linux 环境要求](LINUX-FIRST.md)装好 Xvfb、Xlib、Pillow、Tk、Tesseract 及字体。使用独立测试档案。终端输出的桌宠地址含本机访问凭据，不要分享。

```sh
PROFILE="$(mktemp -d)"
xvfb-run -a -s "-screen 0 1400x650x24 -nolisten tcp" \
  python3 -m desktop.host --no-browser --profile "$PROFILE" --owned-x11-draft --vision-pixel-review
```

在本机浏览器打开终端给出的地址。测试窗口运行在隔离显示中，普通桌面不会显示该窗口。

1. 在「合成图像核对」选择样例，核对图片、问题与接收方后确认。左、右、空白分别给出左、右、等待。判定器读取两个固定位置的像素，不抓用户屏幕、不联网、不调用模型。候选不会进入执行器。
2. 输入「在自有 X11 测试窗写草稿：314159」。只接受 4 至 12 位虚构数字。核对任务后批准一次。程序在自己的临时窗口输入、截图、OCR 读回并关闭。回执不表示保存文件或向外部软件写入。
3. 草稿待批时可输入「排队算 4+5」或「紧急排队算 2+3」。草稿结束后输入「查看计算队列」和「审阅下一项计算」。单独批准或拒绝新任务。队列最多八项，重复表达式不入队。有普通项等待时连续选取两项紧急提案后轮到普通项。队列不抢占正在执行的任务，不自动批准，关闭 Host 后清空。可用「清空计算队列」提前清除。
4. Linux 上本轮核验到计算提案的独立审阅和拒绝。系统计算器执行器仍需 Linux 后端。旧草稿许可及视觉确认都不能批准计算。

## 复验

```sh
XK_TEST_OWNED_X11_DRAFT=1 OMP_THREAD_LIMIT=1 python3 -m unittest \
  desktop.qa.test_linux_foreground_review desktop.execution.test_linux_owned_draft \
  desktop.test_owned_x11_host desktop.test_owned_x11_queue_cross desktop.test_owned_x11_archive \
  desktop.test_host_watch_coexistence desktop.test_foreground_calculator_queue \
  desktop.grounding.test_vision_review desktop.grounding.test_vision_decision
node --test desktop/pet/tests/test_review_text_feedback.cjs desktop/pet/tests/test_vision_review_panel.cjs
```

下一步在 Host 内验证可移动目标窗口的定位、经批准保存及重启读回。沿用现有单次提交约束，结果未知时先重新观察。另行验证真实模型、真实麦克风和长期监看。固定坐标、固定颜色的样例不能作为通用视觉理解证据。

本轮 Linux 回归覆盖 953 项 Python 测试，942 项通过、11 项跳过。JavaScript 组合测试 183 项通过。修改队列只读提示后，另行复跑本轮变更涉及的 57 项 Python 与 42 项界面测试，均通过。以上集合有重叠。
