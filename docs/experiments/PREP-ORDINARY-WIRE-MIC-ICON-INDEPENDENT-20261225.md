# 普通ASR私有TLS与原麦图标独立复验（2026-12-25，初次候选）

基main `1e3560e1d2656d923ffe6cbe63086685325754a7`；只公开代码与专用云替身，未用实体设备、原电脑或用户数据/Key/真API，未安装SDK；未映射GTK真实窗口或截图。在拟最终候选下保留独立初绿与发现边界，后续修复另精确记录。

## A 原普通ASR固定127 wire：独立14项实际绿，watcher边界待专项核

本机clean immutable `977bad6463420fed5e718561eafa3d954b4d54a5/tree9438bc1dcb9d2b21a8ab0858d38f6bc701933fbc`，父main基线。5 blob：ordinary_asr 0fff8210946c0be0f008bf8e243c395155691b62、ordinary_asr_wire 03f4d90064d0ee01e37a5668bca021813be55529、ordinary_source_fixture 0d762785927029ba9c5b7ace4b0d4b01834f33da、test_ordinary_asr_wire ce2fc41c162ad840ee0d4c4ac135f5c1b4d7a589、test_ordinary_source_wire fdf0c619e21b61ccfa3bbf929e491daa2299884c。
实际原模块：
```
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest desktop.assistant.test_ordinary_asr_wire desktop.qa.test_ordinary_source_wire -v
```
**13/13 9.194s**（11私有TLS+2原Capture→真实选段WAV→私有ASR→原Host）；0skip。真实私有CA/证书校验、fixed path/canonical唯一file/伪key/MIME/CL+TE/重复header/8KiB/UTF8/hidden sentinel decoded拒、redirect/错误不重试、精准握手后current、auto_open=0、绝对截止与 held body关麦本机清退；不声称远端实际释放或费用。原Host 44.1k使用脚本PCM，无实体麦。额外1/1 .379s使用同实际TLS test helper、patch真实socket查验，官方公网0；输出 `{numericAddressLookups:1,numericLoopbackConnects:1,forbiddenCredentialConnects:0,actualProvider:false}`，仅127.0.0.1 数字参数（不保证底层系统任何DNS行为的全局隔离），伪非fixture credential不触connect。整体exit0、0skip。

额外复现精确脚本（对应树 `PYTHONDONTWRITEBYTECODE=1 python3 -B -`，与原模块共用专用测试证书，不使用实际Key）：
```python
from dataclasses import replace
import socket,unittest
from unittest.mock import patch
from desktop.assistant import test_ordinary_asr_wire as t
from desktop.assistant.ordinary_asr import _request
from desktop.assistant.test_ordinary_asr import audio
class NoExternal(unittest.TestCase):
    server=t.LoopbackASRWire.server;direct=t.LoopbackASRWire.direct
    def test_numeric_only_and_nonfixture_credential_never_connects(self):
        seen=[]; real=socket.getaddrinfo; actual_connect=socket.socket.connect; peers=[]
        def address(host,*args,**kw):
            seen.append(host);self.assertEqual(host,"127.0.0.1");return real(host,*args,**kw)
        def connect(sock,addr):
            peers.append(addr[0]); self.assertEqual(addr[0],"127.0.0.1");return actual_connect(sock,addr)
        w=self.server()
        with patch.object(socket,"getaddrinfo",side_effect=address),patch.object(socket.socket,"connect",connect):
            _,r=self.direct(w)
        self.assertEqual(r.status,200);self.assertEqual(seen,["127.0.0.1"]);self.assertEqual(peers,["127.0.0.1"])
        w2=self.server();bad=replace(_request(audio(40)),headers=(("Authorization","Bearer unapproved-fictional"),))
        with patch.object(socket,"getaddrinfo",side_effect=address),patch.object(socket.socket,"connect",connect):
            _,r=self.direct(w2,bad)
        self.assertIsNone(r);self.assertEqual(w2.report()["connectionAttempts"],0);self.assertEqual(self.srv.calls,0)
        self.assertEqual(seen,["127.0.0.1"]);self.assertEqual(peers,["127.0.0.1"])
        print(dict(numericAddressLookups=len(seen),numericLoopbackConnects=len(peers),forbiddenCredentialConnects=0,actualProvider=False))
unittest.main(verbosity=2)
```
初独立13+1确实绿。A self-review另发现post finally watcher join(.2)后若可信callback仍阻塞，report.drained=false与新请求能否继续的矛盾；此时仅静审、另专项真值待A，不把旧14当最终签。真实模式仍不能使用fixture对象；当前watcher与close已知不证明公网ASR可撤回或真实费用。

## C 原麦按钮视觉与可访问状态：原2绿，独立可访问性1红

本机clean immutable `04064dc607eb4813649d198c7cb1697e7d917559/tree73323886f418a4a023651c26dc361ce30102abb1`，父main基线。原HTML068b8e3945ae25f8b31414979de5da377623e5ce、CSS8ced91af9b591aa839424f300ae10a2926d75c42、pet.js df51caeebc1501a94c3ef086beb7f69b3a23c796、test9b15c23a894e0104d13eecc9f08925bc47b55d5f。
```
node --test --test-name-pattern='native shortcut microphone|microphone icon cannot' desktop/pet/tests/test_pet_split.cjs
```
实际原JS/DOM替身2/2（.279s）。CSS源 `pet.css [hidden]{display:none!important}` 作用于新保留hidden+aria-hidden的两原label；原按钮49×48、single id、原手势/点击/授权逻辑、顶部控件保持。图标颜色和slash/dash区分off/on/pending/unknown，未实机WebKit显示、未见真实截图。

额外独立1实际红（exit1）：同原UI新测试含的坏rev=0且假active wake，原代码仅glyph判unknown，却实际ARIA contradictory：
```
{"glyph":"unknown","ariaPressed":"true","ariaLabel":"语音静音","title":"麦克风状态未确认","commands":0}
AssertionError: unconfirmed microphone glyph must not claim active via accessibility
'true' !== 'mixed'
```
原按钮没执行额外命令，不是实际权限漏洞，但无文字图标的无障碍状态不能错误声称已开。C/root已收，修仅glyph unknown当下的ARIA label/mixed及相应pending展示，不改原gesture/Host gate/顶部控制；原确定release_unknown语义保留。独立脚本用原 fixture 模块前段、不写生产：
```js
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),
      {createRequire}=require('node:module');
const file=path.resolve('desktop/pet/tests/test_pet_split.cjs'),script=fs.readFileSync(file,'utf8');
const cut=script.indexOf('\n'+'test('); assert.ok(cut>0);
const f=new Function('require','__dirname',script.slice(0,cut)+'\nreturn fixture()')
  (createRequire(file),path.dirname(file));
f.click('summon');
f.observe({phase:'idle',voice:{available:true,active:true,stage:'wake',captureRevision:0}});
const v=f.$('voice');
console.log(JSON.stringify({glyph:v.dataset.micState,ariaPressed:v.attrs['aria-pressed'],
 ariaLabel:v.attrs['aria-label'],title:v.attrs.title,commands:f.commands.length}));
assert.equal(v.dataset.micState,'unknown');
assert.equal(v.attrs['aria-pressed'],'mixed','unconfirmed microphone glyph must not claim active via accessibility');
assert.equal(v.attrs['aria-label'],'麦克风状态未确认');
```
保旧红，修后真实原DOM替身继续原2和新精确负例。未经用户/真设备验证，不声称所见实际桌面最终样式。


## A 最终 watcher 闭锁专项（独立两定向通过）

A 初次代码的远端精确历史父：`75b265493a22f6da6e55fccb0d016206eb4d080c/tree9438bc1dcb9d2b21a8ab0858d38f6bc701933fbc`，与上述实际本机977bad646同树。A 自己的确定性 held watcher 测试实际红（0.937483468s 的脚本内执行时间；B 未独立重跑该旧红）：
```json
{"first_status":200,"first_drained":false,"first_live":true,"successor_status":200,"actual_owned_receiver_calls":2,"actual_external":0}
```
既不能确认旧 watcher 清退，又产生后续真实自有TLS请求，故不签初绿为最终通过。

最终本机 clean immutable `8a08343e2bc39da9d7bcc9df9638899ff62ad0c8/tree3ed55da8b7e3c9e5e2da3ce966da0992b150190a`；公开精确 `370ee93e622896218a6f8ddbaa4ed7d429b38ae4`。独立逐5远端 blob 核验一致：

| 路径（desktop/assistant 除最后一行）| SHA |
|---|---|
| ordinary_asr.py | 0fff8210946c0be0f008bf8e243c395155691b62 |
| ordinary_asr_wire.py | be1350ec3117fd52ba22f89fdf9ce50005fbb0a3 |
| ordinary_source_fixture.py | 0d762785927029ba9c5b7ace4b0d4b01834f33da |
| test_ordinary_asr_wire.py | d68e60d61fccd996c9b086d0f1de56f053f9a65d |
| desktop/qa/test_ordinary_source_wire.py | fdf0c619e21b61ccfa3bbf929e491daa2299884c |

实际独立复验命令（同隔离公开代码环境，0设备/外部API）：
```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u DBUS_SESSION_BUS_ADDRESS -u XAUTHORITY -u XK_POINT_ASR_MODEL PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest -v \
  desktop.assistant.test_ordinary_asr_wire.LoopbackASRWire.test_unknown_watcher_exit_denies_response_and_successor \
  desktop.qa.test_ordinary_source_wire.OrdinarySourceWire.test_actual_original_capture_close_stops_held_tls_body_no_delivery
```
**最终2/2，0.975s，exit0，无skip**。修后仍活着的 watcher 或未知 socket 关闭证据均拒回执、旧transport不可逆关闭、不派下次；晚 watcher 退出也不复活。真实软件关麦时正在持有本机TLS响应body，旧候选不送原Host。该守卫只证明本机请求与清退，不能证明外部服务取消、未计费、物理采样开始时间或真实模型。A 全部48/48为其实际独立矩阵；此处初版13+1与终版2不累计为一份同树矩阵。

## C 最终同一麦按钮图标及ARIA（独立原2 + 原红复验）

最终本机 clean immutable `fe99d3edd7483d3f3ca196eefdcec46d57ab6326/tree759e1198ad3e60cc982ddcd989f9a490e718a17d`，公开精确 `cd2c31733fdc32558966e451ec3e44bb63683b1b`（初版公开 `ec126ba9b8e26b0c59e32462667eaf9da3cff1f1`，保留上述红）。终版远端六blob逐一读回确证：

| 路径 | SHA |
|---|---|
| desktop/pet/web/index.html | b46b1ec2bbd12964fedad3ac0cca516d81ae1059 |
| desktop/pet/web/pet-interaction.css | 8ced91af9b591aa839424f300ae10a2926d75c42 |
| desktop/pet/web/pet.js | d456c3b9860d1d2c2690a32be5800670d913a8d4 |
| desktop/pet/tests/test_pet_split.cjs | a76ff334dc59f53fb1f9812a8a301267adc9a1f6 |
| desktop/pet/tests/check_compact_controls.py | 22a4e9bc9d14c7f12b75e6c478c635be32dcd26a |
| docs/experiments/PREP-NATIVE-MIC-ICON-20261225.md | 346b8d5d4c7ac4f2e5a006a8f13860502141cbbd |

终版在同洁净树重跑原Node两测试：**2/2 pass、0.398738139s、0skip**。原真实JS/DOM替身见证：单一原按钮、hidden/aria-hidden原两文字、SVG非独立焦点/不吃点击；原49×48 CSS；无配套可信pointerdown的点击零命令，有对应pointerdown才发原voice_capture和原revision，pending/旧poll不谎报active，known starting取消标签保留，待关麦与unknown用mixed，disconnect恢复旧可访问标签/title/pressed/图标状态及原焦点，未知不再发新命令。原顶部操作控件、授权/命令/Host未改变。原compact fixture仅补原真实captureRevision（1/2）；非生产能力变化。

上文独立malformed captureRevision=0脚本**原断言不改再跑1/1 exit0**，结果从矛盾的pressed=true/语音静音变为：
```json
{"glyph":"unknown","ariaPressed":"mixed","ariaLabel":"麦克风状态未确认","title":"麦克风状态未确认","commands":0}
```
两原定向加原独立红复验为终版3/3，C自己的广矩阵132/132另计。实际静态CSS有 `[hidden]{display:none!important}`，保留原文字节点兼容旧代码而隐藏视觉和可访问树；动态title/ARIA明示状态，不从glyph/ACK取得许可。只原DOM替身和CSS/代码事实，没有启动真实桌宠、WebKit/窗口/物理点击、麦克风、屏幕或外部服务，不宣称真实视觉和触感完成；最终仍需本人实际见证。A/C生产路径没有在本证据分支改写，主线合并及真实用户许可由主控另行处理。
