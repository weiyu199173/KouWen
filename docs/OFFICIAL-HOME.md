# 官方主页与 README · 最终视觉版

本文件说明 2026-12-27 最终视觉版「引力场 / 视界」的公开入口。此前暖金、旧分层角色与其官网设计不再作为现行标准；需要追溯时查 Git 历史。

## 唯一视觉标准与素材

- [引力场手册](echo/index.html)：黑场、单色 K、引力光带、颜色与布局规范、图标与姿态样本。
- [视界动作库](motion/README.md)：27 项动作模型、制作源、回归测试及演示范围。
- [官网](https://weiyu199173.github.io/KouWen/) · [视界](https://weiyu199173.github.io/KouWen/motion.html) · [视觉手册](https://weiyu199173.github.io/KouWen/docs/echo/index.html)。
- README 横幅为 `docs/media/event-horizon.svg`；静态角色为 `docs/media/black-hole.png`。
- 官网由 `site/index.html`、`site/horizon.js` 与 `site/assets/` 构成。新版光学模型与动作曲线来自 `docs/motion/model.js`，无旧版分层纹理回退；`core.webp` 为最终静态回退。
- `site/assets/black-hole.png` 与 256px K 应用图标一致；`social-preview.png` 是最终 K 标志、最终光场与标准字体的 1280×640 社交预览。GitHub 仓库社交预览配置须单独保存，添加图像文件不等于配置已生效。
- 官网页面和动作室均为纯本地状态可视化：虚构订单、语音波纹、鼠标、屏幕、核验和授权是示例。它们不采集麦克风或屏幕、不执行真实电脑操作、不连接模型或服务器。实际项目能力与限制见 [PROJECT-STATUS](PROJECT-STATUS.md)。

## 静态发布

发布到 GitHub Pages 的 gh-pages 当前树应仅包含以下内容：

| 源 | 发布路径 |
|---|---|
| site/index.html | /index.html |
| site/horizon.js | /horizon.js |
| site/motion.html | /motion.html |
| site/llms.txt | /llms.txt |
| site/assets/* | /assets/* |
| docs/echo/* | /docs/echo/* |
| docs/motion/model.js | /docs/motion/model.js |
| LICENSE | /LICENSE |
| 空文件 | /.nojekyll |

不要发布整个开发仓库、原设计研究资料、旧分层纹理或旧运行时。旧 Git 历史不重写。

## 复查

运行 `python3 site/test_site.py`，有 Node.js 时同时运行 `node docs/motion/test.cjs`。官网三段概念演示与动作室应能在桌面、移动视窗离线打开；验证链接、最终素材，以及减少动效设置。该验证不代表真实桌面操控或三平台功耗验收。
