# 卡 01 · 观察页拥塞时保留最新采样

基线 `42fb78a81437e110442172414d94ed893aef6d3c`。观察页从本机浏览器已获准的视频帧做只读采样。本改动不增加采集权限、不改变浏览器请求频率或单窗/整屏范围，也不改原生 X11 的操作、确认、执行前重检或模型请求。

## 为什么改

原观察页在 `toBlob` 未返回期间跳过采样。在持续慢压缩下，短变化既不会出现在本地预览，也不会成为“这里有变化，但未留图”的证据。现在按原来约 180 ms 最小间隔继续采：全页最多一个在途压缩，另留最新待压缩样本的一条元数据。被覆盖的样本标明未留图，不回填旧画面。新旧任务、共享范围、几何和时间检查仍分别生效；改口后的浏览器证据截止点使用已有 `evidenceAfter`，截止后新采即使像素相同也新建画面修订。

待压缩队列不复制原始像素，只引用刚画完的当前画布和样本记录。依据 [HTML 标准的 toBlob 算法](https://html.spec.whatwg.org/multipage/canvas.html#dom-canvas-toblob)，调用时复制画布位图，随后异步序列化；完成回调只能关联启动时的共享、几何及画面修订。停止立即清空本页引用、画布和等待项；浏览器内部已经开始的压缩不能撤回，一旦回调也不会写回旧范围。若浏览器永不返回回调，本页不会再积压第二个编码，但需要重开页面才能恢复压缩。未测原生浏览器内存高水位。历史继续最多 64 条、10 秒；合成稳定重复帧可共享一个 Blob。

## 复验

```sh
node --test desktop/pet/tests/test_timeline_newest_encode.cjs desktop/pet/tests/test_timeline_resize_decode.cjs
python3 -B -m unittest -q desktop.control.test_revision desktop.control.test_boundaries
# 用旧 timeline.js 复跑相同观察测试，断言预计失败：
XK_OBSERVATION_BASELINE=/path/to/pristine/desktop/pet/web/timeline.js \
  node --test desktop/pet/tests/test_timeline_newest_encode.cjs
```

Debian 13 x86_64、Node 24.24.0、Python 3.12.16。相同模拟时钟输入 64 个 640×360 呈现样本，每隔 200 ms；假压缩固定回调于 650 ms 后。单帧角落闪变出现 9 次，另有阶段式全屏变化。下面含确实进入采样和确实开始压缩的分别计数；不把未留图的变化算作保留证据。

| 指标 | 基线 | 候选 |
|---|---:|---:|
| 采样 / 呈现 | 16 / 64 | 64 / 64 |
| 看见闪变 / 确实开始压缩该闪变 | 2 / 2 | 9 / 7 |
| 实际启动压缩 | 16 | 18 |
| 在途 / 待压缩峰值 | 1 / 0 | 1 / 1 |
| 样本历史 / 唯一 Blob 峰值 | 13 / 12 | 51 / 15 |
| 启动压缩时样本年龄 p50 / 最坏 | 0 / 0 ms | 50 / 150 ms |
| Node 假画布单次采样处理 p50 / 最坏 | 0.151 / 20.613 ms | 2.769 / 9.847 ms |

样本年龄是模拟时钟；处理耗时是 Node/V8 测试环境的墙钟时间，不含浏览器原生压缩，也不能预测真实浏览器开销。基线相同断言 5 项失败；候选合成 Node 13 项及原生监督入口替身组 13 项通过。原生组补证同像素、同焦点改口仍由现有 CLI 重新取相异的 Frame 对象，两次采集、零输入。旁跑宿主时间轴测试时，7 项在沙箱无可写临时目录的初始化阶段失败；未对宿主开本机服务或做浏览器集成测试。模拟浏览器分支回放有 0 次网络调用、0 次旧共享写回。画面更新速度高于取样的瞬变、真实 RAM、实机 X11/视频采集和真实模型仍未测。

### 细微变化与留图证据

旧版在上一张图已编码时允许用色差阈值复用旧图。一张有细微变化、从未编码的新采样，因而可能被当作当时确有留图。修正后，只有像素完全相同才共享已编码或编码中的图；否则记录新版本，按原有单槽队列等待，来不及留图则明确标记缺口。没有增加原始帧存储或共享范围。

一个 **合成时钟** 负载：640×360、64 次呈现，每 200 ms 一次，单路编码每次 650 ms；先静止，再交替改变一个颜色通道 20。旧版 1 次编码、64 条留图引用（其中 30 条错配）、0 个显式缺口；修正后 20 次编码、24 条留图、40 个显式缺口、0 条错配。两者均采样 64 次且同时最多一次编码。这个负载用于显示正确性与覆盖率的取舍，不是浏览器或设备性能证据。

```sh
XK_OBSERVATION_BASELINE=/path/to/original-card01/timeline.js node --test --test-name-pattern='low-delta workload' desktop/pet/tests/test_timeline_newest_encode.cjs
node --test desktop/pet/tests/test_timeline_newest_encode.cjs desktop/pet/tests/test_timeline_resize_decode.cjs
```
