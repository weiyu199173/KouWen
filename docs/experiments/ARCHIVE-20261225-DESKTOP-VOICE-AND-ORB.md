# 2026-12-25 · 官方桌面、普通语音与黑洞视觉交接

负责人 11:49（UTC+08）要求整理归档、合入已具备条件的内容，并继续后续开发。此文只记录实际证据和选定基线，不改 CORE、产品验收标准或 7×8 阶段。原仓库 xukong-kouwen 仅存档，不再开发；本次不发布正式软件、不删除分支。

## 合入前快照

- 公共主线原点 `73bd047c3f4b1edd66eeb71df967dcd92d8e620b`，tree `6295bda682ba9d3ff91556252cd3d47af20cbc7f`。
- 278 个 heads/tags 引用，769 可达提交，Git bundle 7,192,312 bytes，SHA-256 `6dda73fde7e89f5afa41792f18810c47c2b068c88a725237ccc05550795a4ba4`。已独立恢复、对照全引用、git fsck 验证。快照私存并交负责人，不公开本机资料、录屏或任何凭据。

## 证据一览与合入边界

| 片区 | 可恢复提交 | 实际证据与状态 |
| --- | --- | --- |
| 官原版完整桌面、单句语音 | [P7](https://github.com/weiyu199173/KouWen/tree/76853d576ac4f821e927be5d6bf2e0e05c236dfe) / [原UI正文修复](https://github.com/weiyu199173/KouWen/tree/046a4d9aab7704236167b69088def921720ba0e6) | 06:40 同官会话首次真实文字，06:49 本人看到新会话；09:31 本人确认真实单句语音与官DSH接通，Host observed row rev1/turn1，真实 reply 6 阶段。旧冗余气泡/按钮与改口未过；046a同声/文正文和细两控件有软件验证。保原 Preview.7 包及原入口。不是整个阶段通过。 |
| 双句自然改口 | [ec4](https://github.com/weiyu199173/KouWen/tree/ec4eb7b797f97316db986e6631165544ab5fd758) / [独立回归](https://github.com/weiyu199173/KouWen/tree/2852709397f4f774771720d8cc5ef4ed2dceeb8e) / [隔离 Desktop runner](https://github.com/weiyu199173/KouWen/tree/72c109853b0fe34c6ca0bf435b8431f329dc8a12) | 同原Host SQLite/原声源/官ASR软件、同实际官 Controller + owned model 两轮；两项真实软件反例修复，B定向4/4。runner A/B各8/8；环境缺官方包/Xvfb、AF_UNIX受限，真实安装/真人双句未验。Preview.8 fixture 不替换 P7 正常包，不改变实权。 |
| 官方工具→原作用域单动作 | [12a0](https://github.com/weiyu199173/KouWen/tree/12a0eebec4a7a22a05a8922c9e758f543956e4ac) | 实际官工具软件调用，原私有 Scope/一步点击回执、独立新帧；整组33/33、独审6/6。取消在 reserve 后可拦输入，unknown不重发，不能当 goal 已达。无默认路由/运行官pair授权，无真实屏、键鼠或模型。 |
| 活动官Pair与原Scope同根授权 | [f8d821c](https://github.com/weiyu199173/KouWen/tree/f8d821ccf419c7987c30f735f6fe555e88906399) | 本轮30/30软件通过，新增真实官工具/Unix验证4项前置不足跳过；专属fixture，不是实际官Desktop runtime或真实设备，旧包默认不扩。保独立。 |
| 用户选定暖铜黑洞 | [8dbbc2c](https://github.com/weiyu199173/KouWen/tree/8dbbc2cdeeeb21d326eeca826e9cbbf47c330a97) | 11:34本人明确认可真实桌面动作预览；纯黑中心、暖铜内厚外薄盘、前后明暗、稀疏微粒、轻量WebGL2、多状态、随机待机及局部鼠标回应。动效在明确标记的只读演示中核，未签真实任务状态、跨平台、声音/操作。完整视觉公开分支作为当前美术恢复基准。 |
| 更大空间姿态 | [b1a36ac](https://github.com/weiyu199173/KouWen/tree/b1a36ac437cc1d52b2c8735b0d4eeb62dcc686bb) | 后续右倾、90°、180°整体转动，108 JS/6 Python及8离屏GLES姿态；本人未验，保独立可回退，不替代8db认可版本。 |
| 连拖、叠窗命中缺口 | [b437](https://github.com/weiyu199173/KouWen/tree/b4375d289e0774e2980b81df1294d5c3ba6cb7a1) / [诊断](https://github.com/weiyu199173/KouWen/tree/f7c6c5e098bd1185e5fa44caf58a3cbed165642e) / [GDK对照](https://github.com/weiyu199173/KouWen/tree/2812f187a49bd071bba6570fa254e1d63599886b) | 29+7软件回归通过但11:09本人实机仍失灵。11:24无补偿及11:27单次自己窗口重绘两轮本人均证失败；切到官DSH后需鼠标移开再进。原收到的 own GTK/DOM/native 事件分别14/14、10/10无拒，显示非空shape83与pin ready；不能断言完整失败次数或合成器根因。2812 GDK精确原形状候选30/30和独审9/9，真人未验，默认关；不扩大透明命中/抢焦点/合成鼠标。 |

## 整合复核

- 普通P7包的 manifest `0bdc7e90`、index `eae3d2f6` 与已真人版一致；本地原打包器重新生成 `0.1.0-preview.7` SHA-256 `b93630a94129ee617591aaf081201a339a6cdf598c404c0a31ad56de0377e7e6`，无安装、发布或联网。
- 原 `test_review_text_feedback` 中过时的工作台按钮断言在组合首轮149/150失败；独立审查确认与用户明确取消按钮的选择矛盾。只修该回归：官真实模式按钮保持隐藏、可信与伪造点击均0 POST；非官本地任务面板仍可打开；原Python官工作台焦点权限/真实会话能力测试保留。组合复测150/150。
- Python定向组合48发现35通过、13明确环境skip（2 AF_UNIX不可用、6官ASR公开锁文件/Node前置、5官runtime fixture）；无失败。分别保A/B此前锁定实际软件验证，不冒本组合已重跑真实官App。
- 最终组合回归：锁定Three r180实际模块两个SHA匹配，Node **176/176**，Python **61发现47通过、14资源skip**（1官archive、2 AF_UNIX、6官公开ASR锁模块、5官runtime fixture）。无失败；原P7包和CORE blob保持精确；本组合没有另跑真实人机任务。
- 当前可安全合源的是P7/046a及不默认启用的原单动作软件接缝。视觉精确8db及其它实验树通过上表恢复；本轮仅接入 [69630d2显式只读视觉归档](https://github.com/weiyu199173/KouWen/tree/69630d28d5207267e708ecccc8373eefc8f2406a)，原P7、原正常native/Host、正常WebP入口不变。视觉归档专项记录其107/107 Node、Python50发现42过/8资源skip；最终定向组合回归见上；独立复核 Node 10/10、Python 5/5，无跳过，18关键路径与P7普通入口一致，56行/CORE精确不变。旧b437及GDK诊断不默认纳入。

- 主线已获负责人明确归档合入授权，以非强制方式由73bd推进至 [26bb93e](https://github.com/weiyu199173/KouWen/commit/26bb93e1ab1ddf11d6b107e98914c851753fc0e4)，公库读回一致；此后仅同步本页状态与README旧历史措辞，无发布。

## 下轮顺序

1. 保留完整官 DSH 原桌面工作台与原授权，普通云模式优先，Live 下一版。真实用户只验收所获明确范围，原API Key留本机；实际异常停止，不盲重试。
2. 先用72c隔离真实官App/Unix fixture 做无需真钱/麦/屏的双句验收；再独立受理本人明确新范围；完整自然语义可随机出题，禁止按天气搭脚本。
3. 主线继续同一活动官session/task/revision承载获准原 Scope，原真实采集、末端输入、独立操作后新帧核验和气泡；当前新授权载体及 Linux 真机输入均未完成，不能把合成当真实执行。
4. 视觉以8db为已认可美术基准。优先2812单变量实机输入对照，随后自由空间动作实机确认；不修改正式默认渲染直至普通原生入口/性能/真任务联动确认。原始3D/WebP诸方案可回退，已拒独立冰蓝及旧raw不可误选。

本次归档仍为阶段2工程推进：2.2 🔴、2.3 🟡；第一阶段仅限定隔离准入，CORE R7与Windows/macOS独立签验未变。正式验收一律回到CORE/TASKS。

## 12:20 视觉阶段定稿

负责人12:20现场确认先定当前视觉、转功能开发。选定 [020ead高画质暖铜候选](https://github.com/weiyu199173/KouWen/tree/020ead640e1082b1192a657d6bac7ab091d01244)（8db父，内分辨率1.5倍，正常档可回退）。本人机实际30.6秒受控只读预览，硬件WebGL2且qualityEffective=high；5.002s累计98 draws、25.002s累计566 draws，约23.4 draw/s（非呈现FPS）；该项目进程群平均单核口径32.7%、合计峰RSS454.5MiB，未触发测试停止线，真实任务/语音/屏/输入0。不是同负荷严格性能对比、长期散热或正式默认验收。b1a空间大角和380e低颗粒仍保持独立未真人候选，不覆盖认可版。正常P7/WebP入口不自动更换；后续重心是叠窗点击、同一官会话连续语音、真实看屏/实际操作/独立核验。
