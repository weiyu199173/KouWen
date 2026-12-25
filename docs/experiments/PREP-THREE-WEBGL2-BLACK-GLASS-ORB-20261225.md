# 三维黑玻璃与液态玻璃视觉试验（独立原生只读候选）

基 **9c328507c97327a873891df8c7767c346e4d9071 / treee9451404d5c8a88b18110059603a956a929cd15c**（已保原正常路线安全/性能）。用户授权单独试Three.js+WebGL2，先按本人实际看过的参考27/28、29–31视觉要点：近纯黑曜石圆玻璃体无默认眼眉/脸、左上柔润白偏玫瑰椭圆光、微铜暖边、下半极细暗金反射弧；吸积盘长轴约球直径2.5–2.65，薄流体、透视椭圆、右上高左下低、物理遮挡后半，前半过球下部，少量金尘；香槟/玫瑰金细丝而不是硬粗金属环，透明桌面不画地板。已确认的原WebP仍默认、原状态、授权、交互、任务、官方DSH不修改。球轮廓、气泡/控件玻璃样式仍须本人真实窗口审美确认，不把程序参数当美术验收。

- 仅此试验的原生QA handler在**原实际 GTK/WebKit/XShape 窗口与原 HTML**中以 exact script slot 选择原Canvas2D或本真实Three renderer，原生产Host/路由/文件均未改。无另一个DSH、模型、个人档案、输入执行、麦或屏。明确 `--confirmed-read-only-orb-preview` 才允许浮球启动，所有业务POST拒（仅专用、有上限、同源 token 的两个纯指标回执可开）。普通旧页仍使用原WebP。独立材质样例选项明确显示“材质样例”，无 taskId/虚假回执；原气泡盘、按钮/输入盒几何及点击逻辑不改。样例X仅移除此样例。
- 真实Three场景三次绘制对象：正交相机中 `SphereGeometry(.99,64,48)` 黑玻璃、长轴5.16（约2.61×球直径）、倾斜70°/旋转18°的透明径向盘面加56限量motes；球实际depthWrite、透明盘depthTest、盘后半物理遮挡，前半掠过球下半；无贴图/脸/外部素材或环境HDR、高耗后处理/阴影。流体径向细丝和柔粉/暖边用自有小shader、程序性形状；环按真实attention/phase选择低亮、明亮/少幅扩张、活动流光，不推断授权或音频内容。
- 标准 WebGL2 context 使用 `failIfMajorPerformanceCaveat:true`, powerPreference:'low-power' 。本机软件renderer（SwiftShader、llvmpipe等）或未能验证类别/不支持时，在启动原WebP前释放原GL、取消帧调度、替换新canvas（一canvas不能保证GL→2D），不会双渲染。renderer分类仅内存固定枚举，不存/送GPU raw identity；硬件是浏览器本地报告类别，并不担保物理GPU/实际温度。DPR≤1.5、普通184×145 logical（约276×218 backing封顶），小窗更少；stable≤~12绘制/s，活跃/拖默认≤~29/s定时+rAF（实际 vsync 可更低）；隐藏停止、reduce单帧、context lost闭旧退回，不自动复试。无实际硬件性能测量。
- 玻璃参考只作用于此明确实验的原compact三个按钮、真实旧气泡/可选明确样例、现输入行：薄双边缘/柔左上高光暖底影、中央清洁深灰黑字、可读系统中文现代字体、极轻影；小范围渐层与alpha，不全屏blur、不抓桌面背景，不冒充真正苹果光线折射。不改官方设置UI，不分发Apple专有字体。普通知识样例亦不是用户已确认外观。

## 官方依赖与本机启动

官方固定 [Three.js r180](https://github.com/mrdoob/three.js/tree/r180)，npm 0.180.0，官网 [WebGLRenderer](https://threejs.org/docs/pages/WebGLRenderer)。官方 `https://registry.npmjs.org/three/-/three-0.180.0.tgz` 实际cloud拉取7750248 bytes，registry integrity sha512-o+qycAMZrh+TsE01GqWUxUIKR1AL0S8pq7zDkYOQw8GqfX8b8VoCKYUoHbhiX5j+7hr8XsuHDVU6+gkQJQKg9w==，对应完整SHA512 **a3eab2700319ae1f93b04d351aa594c5420a47500bd12f29abbcc3918390c3c1aa7d7f1bf15a022985281db8625f98feee1afc5ecb870d553afa09102502a0f7**、gitHead0af9729d0c143a86a1d725d6e2c3ad83301f3f34、MIT license完整保留（实际1081B hash在lock）。运行时不调用外网/不CDN、不npm install或运行脚本、不写入普通Host资源目录。调用者给绝对已校验tgz路径；仅两个min官方 ES modules 338908+381124 bytes 用同源内存HTTP服务，其SHA256见固定lock，二次验证完整包+成员，拒symlink/非匹配。无第三方图片/示例材质/字体。

使用之前已能启动原GTK的系统Python及原WebKitGTK4.1、X11/XWayland：
```
PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B -m desktop.qa.native_three_orb_preview --renderer three --three-archive /absolute/three-0.180.0.tgz --confirmed-read-only-orb-preview --glass-sample
```
仅球可去掉 --glass-sample。等价原Canvas2D对照使用 --renderer canvas2d 去掉archive。两种均不打开DSH/用户资料、不输入/发送真实模型。右键退出。先正常关闭旧球避免同时两个浮球，不必改官DSH或设置。
可选 `--warmup-seconds 5..180 --sample-seconds 5..180`，只读聚合 `window.XukongThreeOrbMetrics.snapshot()`，callback/draw实际累计、状态/renderer/webgl2/elapsedMs；指标内存更新不逐帧改DOM，可从同源已授权只读QA handler两次固定baseline/final JSON线获取，不输出token、raw GPU、屏幕或个人信息。未准备成功/软件退回应诚实报告fallback，不能把旧Canvas展示认作Three真实画质。

## 实际软件证据、未验

```
KOUWEN_THREE_QA_MODULE_DIR=/tmp/… node --test desktop/pet/tests/test_three_orb_controls.mjs
KOUWEN_THREE_QA_ARCHIVE=/tmp/…/three-0.180.0.tgz python3 -B -m unittest desktop.qa.test_native_three_orb_preview -v
node --test desktop/pet/tests/test_orb_load.cjs desktop/pet/tests/test_pet_split.cjs desktop/pet/tests/test_task_briefing.cjs desktop/pet/tests/test_review_text_feedback.cjs
```
实际官方r180真实Node import 与actual Three Geometry/depth/矩阵、三渲染对象及56粒、状态/硬件识别纯测试 **4/4** .273s；虚构Profile原真实本机HTTP及归档/两条metrics、无业务命令 **4/4** .919s，指标类型再窄修后 **4/4** .940s，不重复累加；原4套JS **156/156** 1.376s。无实际OpenGL browser/GTK窗口/用户机/真实API；cloud存在Chromium shell但 /usr/lib/chromium/chromium实际binary不存在，单次尝试退出127、未到shader/render，Playwright自有binary也缺，未下载浏览器、未伪截图。未来本人实际窗口需核硬件ready/无重复渲染后观看27/28参考并调细节；原DSH保持闲置，基线→Canvas2D→Three用固定同条件窗口测自身进程树CPU/RSS/真实计数。若软件退回，说明本机不具足够证据，不为测试关闭保护。

B的独立真实性能采样工具 **60d87adae85cd525d4a02b231927701438fa47e1 / treead2f720c46704505f2b2bdf2e1ea30d905e75eb3** 仅3路径另行exact摘入；不覆盖A官Voice主线或既有安全版本。用户最终完整体验仍须原生本人现场。
