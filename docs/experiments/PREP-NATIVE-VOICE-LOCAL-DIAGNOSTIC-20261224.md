# 本机一次听写诊断（2026-12-24）

**只用于定位本机原宠听写；不是正式持续语音操控产品，不是2.2/2.3/2.7等验收。**

## 首轮实证与局限

此前独立冻结 `1945bad88ba13ffe09ed6d2a288b796769d48653` / tree `423014039a19e9e8cc1dab41fcbf419974f7f743` 的限定真实视觉尝试在本人Linux上未完成，退出2：`voice_confirmed=false`、`voice_release_known=true`、所有 Files/Messages/判断/输入/目标点击数0，terminal=null，child_exit=0。没有真实视觉判断或已执行证据；未定位具体听写停点。该一次许可已结束，独立旧候选保留，不合入正式主线、不再用旧许可开真服务。本人另有普通原生听写识别成功的实际经历，因此不将本次未完成判为麦克风硬件故障，不改系统音量/设备或VAD门。

独立B旧树真Host + 合成PortAudio + 原JS/bridge实际本机HTTP：折叠球点击麦克风200，实际草稿已发布，但取稿按钮祖先panel仍hidden，状态小卡无操作入口；显式另开键盘才可领取、修正、同稿发送建立原委托，原查看详情/预览/范围准备仅本机且未grant。首轮独立测试夹具缺split DOM判定，未到麦克风；修夹具后通过。这证明旧UI存在可发现性缺口，**不证明该缺口就是本人首轮原因**。证据独立分支 `ac0abe4`。

独立C旧树：公开0.wav、48k脚本ADC、实际LocalASR+原Capture/FIR/Controller+原HTTP真实本机生成27字合成草稿，取得实际release、exact draft领取/确认及SQLite根；缺/错token拒绝，初始真实网络0。44100原带时钟arm拒、实际release、草稿0；并非本人设备采样率证据。C `66027e9ad89f6e4e8367c5dab8c0c05c11b2b51d` 三个原语音文件确切内容，60/60（含真公开样音）；可选聚合observer默认None，不改原VAD/时钟/截止/Stop门。仅在**此**QA启用：配置/已审计时钟采样率、有效帧/静音/高能量累计、最大连续区间、聚合RMS/峰值/削顶与固定阶段/失败枚举；不保存原音、逐帧轨迹、正文、识别身份或设备标识。持续高于原阈值且未积累足够句尾静音是观察，不等于噪声、硬件缺陷或已经查明原因。

## 最小收尾

- 实际运行入口强制 `--local-rehearsal`。没有Key输入/接受、DeepSeekReceiver/真实服务构造、SDK请求或视觉/输入能力；原Host原始私页直接dispatch亦由 `PetPreview.enabled=False` 独立拒绝，平台open不可调用。既有本机renderer、一次性听写12秒（原4秒起声窗口）、原90秒稿件核对保持；本机预演最长180秒，不续期。原屏幕图片/点击预算、旧真实批次guard源码不变，但该独立CLI禁止启动原实际服务路径。普通原生启动行为不变。
- 用户亲自开麦，短说「点击按钮」即可，等待实际本地识别且原实际释放；首个已释放草稿只自动展开原短框，不抢焦点、不自动填入或发送、不重复打开同稿。自己点填入、核对或显式修正本次固定虚构目标，实际发送仅本机建根，不得打开看屏预览。显示原结果和本机倒计时、准确失败阶段；原生窗口关闭/关麦/失联撤回，最终清理后有可关闭且限时的本机诊断结果，附固定计数，不仅stdout。独立真实用户尚未执行这个修复后的诊断。
- 没有另增真实确认次数，也没有扩大或重启此前真实授权。用户明确未来应是一次明确起始语音操控许可后持续会话与自然任务，而不是每句转成手工取稿/确认；本次只是最小本机症状诊断。正式后续在原Host/DSH上区分普通语音对话与电脑操控权限，连续本地断句/真实声源/明确操控许可范围内自主理解和推进；自然起声/停止/改口优先、任务修订和动作结果未核实不重发，不凭语音对话授予全部设备。

## 使用（仅隔离诊断）

在已匹配本候选、临时依赖与公共语音缓存核对完成的原Linux环境：
```sh
assets="$HOME/.cache/kouwen-qa-voice"
python3 -B -m desktop.qa.real_visual_batch_launcher --check-assets \
  --voice-model "$assets/model" --asr-deps "$assets/python" \
  --voice-native-libs "$assets/native/usr/lib/x86_64-linux-gnu"
# 仅本人同意并操作本地听写后运行，绝不输入密钥：
python3 -B -m desktop.qa.real_visual_batch_launcher --local-rehearsal \
  --voice-model "$assets/model" --asr-deps "$assets/python" \
  --voice-native-libs "$assets/native/usr/lib/x86_64-linux-gnu"
```

原暂存档案仍为私有tmpfs、清理；聚合结果只在本人本机这次诊断中展示，不上传到任何服务。若没有完整回执，诚实保留未知，不能自动再开麦或声称成功。回退是关闭独立临时测试并使用原main；不需要改系统、用户配置、密钥或正式权限。

## 本人实际无Key定向证据（后续）

固定诊断公开提交 `f34df88dd566a5dec72dd16b49db1c0b9d87c360` / tree `881a568e909d54bdf412e9bcf65ba40ad4a8a33e`：本人实际启动麦克风，诊断显示 mic requested/started/opened=true，配置请求44100Hz，timed_arm_rejected、timed_armed=false、有效帧0、无草稿、已确认真实释放。服务请求、图片、点击、其他输入全部0。这次明确定位的是该版本带采集时钟的44100Hz未获审计门，不是推测的能量、噪声或原宠草稿隐藏；旧首轮仍原因未定。本人另有正常原生听写成功的实证，不改系统设置，不重开真实服务。由独立声学线新增严格可核验采样率支持/回归，既有不支持或失效时钟仍拒；持续语音原型也必须复用经验证的同一原Capture而非降低时钟门。不凭本次诊断改变正式阶段。
