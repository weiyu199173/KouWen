# P7 显式 Three 高画质接缝（未默认启用）

基线：正式可选 Three 接缝 [2df45f2](https://github.com/weiyu199173/KouWen/commit/2df45f2f063dd7f9962f8618c02b4087740718bc)，直接复用用户已选择的只读暖色高档 [020ead](https://github.com/weiyu199173/KouWen/commit/020ead640e1082b1192a657d6bac7ab091d01244)（原暖色 [8dbbc2c](https://github.com/weiyu199173/KouWen/commit/8dbbc2cdeeeb21d326eeca826e9cbbf47c330a97)）。现 main adc6d0f090c6f2b12340bdcf4a32fe7b38f22a60。用户12:20明确先定此次高画质观感并推进其他功能；12:24明确后续开发不使用本人机，全部做完再联合实机。不是长期热负荷验收或默认切换授权。

仅真实配对原 P7 启动新增本地选项：保留原命令全部明示同意/官方 App 参数，在其上附加 `--orb-renderer three --three-archive <exact verified absolute official r180 tarball> --orb-quality high`。省略质量选项仍是 balanced；`--orb-quality balanced` 明示等价；WebP 默认、WebP 与质量参数混用拒绝，未改变语音、Stop、任务、官方配置、密钥及配对授权，不新增设置持久字段，不加载 QA 控件/演示/采样票。原资产验证与固定 GET 白名单不变，原 POST、身份、作用域、Host 实际观察均不变；正式 paired 本页原固定本地聚合至多追加一枚 qualityEffective，不读取 QA ticket，不发 QA POST。不读取设备温度/GPU 用率/真实用户数据，不自动启用 high。

- 020 精确 controls 源 blob `8fdb83b010e0086bd6d1bdc63641c5bc84a98adf`；普通内部光栅220×174、紧凑152×120，高330×261/228×180，DPR硬上限1.5；活跃约30 FPS目标回调、待机45ms。逻辑/原生尺寸及实际8db暖色 shader/scene/pure-black horizon、交互命中均不变。没有第二绘制器、粒子或额外 draw pass。
- 同一画质预算下、本页可见连续慢帧（六次累计间隔至少 max(100ms,2.5×budget)，快间隔减少计数）自动单向降至 balanced；隐藏、离页、停止调度或减动效重置证据，单次长间隔不降，不能自动升档。较大 framebuffer 分配/resize 或 GL 错误直接原有单次退役→先释放 scene/renderer/context→恢复原 WebP 与正常几何。故障不是对官方任务的Stop；不会重试/取消模型。仍保持2df的 appearance-follow、拖动与真实Host状态来源。
- 正常页/只读 QA 启动默认没有 high；本次不是另改只读性能入口，先前020独立可比。用户原020真机30.6s只读试验：起始约85°C、峰91°C、平均自有进程组32.7%单核、聚合峰RSS454.5MiB；hardware/WebGL2 high始终，5s/25s实际draw计数98/566，即23.4 draw/s（并非显示器FPS）。旧8db另一时段20.5 draw/s，不能据此做同负载CPU比。另时段实际峰103°C时旧球已关闭，不能归因于球；本次没有新本人机观测、官方 App、麦、API、屏。长时热负载/真实paired视觉与输入仍待本人有空冷却后一次统一验收。

## 本次实际云软件复验（合成数据，无真模型/设备）

```
KOUWEN_THREE_QA_MODULE_DIR="$PWD/.qa" node --test desktop/pet/tests/test_orb_load.cjs desktop/pet/tests/test_three_orb_controls.mjs desktop/pet/tests/test_three_preview_glass.cjs desktop/pet/experiments/orb-motion-contract.test.mjs desktop/pet/tests/test_pet_split.cjs
KOUWEN_THREE_QA_ARCHIVE="$PWD/.qa/three-0.180.0.tgz" PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.qa.test_paired_real_three_renderer desktop.qa.test_native_three_orb_preview desktop.qa.test_native_orb_perf_measure desktop.native.test_linux_orb_anchor desktop.qa.test_native_official_companion_text desktop.assistant.test_official_appearance desktop.qa.test_official_workbench_focus desktop.qa.test_native_official_voice_pair -q
```

额度中断前实际Node111/111、Python54发现46通过8原skip，尚未commit的云临时目录随后随云环境重置丢失。恢复后从已公开精确2df/treea41d重建差量，对官方r180固定tar实际SHA512再次校验，执行上述完整相同聚焦组。

恢复后实际Node **111/111**（1191.765ms），真实锁Three r180几何与原DOM。新三项直接执行实际 renderer 源（仅依赖为合成 DOM/GL/时钟）：预算/单向 guard；可见连续慢帧同一renderer 330×261原地降220×174、隐藏0、停顿重置、只一个timer或RAF、不自动升级；大光栅分配异常与soft renderer按原释放顺序一次回退。原paired启动断言增强：high固定本地聚合可降不可升，无QA ticket访问、无QA timer、恢复属性后一个原layered。非GPU测速。

恢复后实际Python **54发现，46通过、8原资源skip**（6官ASR依赖及2 AF_UNIX环境，10.565s）；新 CLI/资产/真实Host 定向4项，真实锁tar和原CompanionHost+SQLite+原HTTP路由（数字127、自有临时profile）验证高档仅新增静态HTML属性、同资源，默认原HTML原字节、无QA POST/无认证绕行；原真实Host接受/模型步/终态/Stop撤权竞态，使用合成官peer回复，不启真实 DSH。没有重新做美术、没有默认部署、没有改变原56验收项。
