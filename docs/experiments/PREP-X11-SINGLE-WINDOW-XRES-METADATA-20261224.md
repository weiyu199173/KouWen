# PREP — X11 单窗客户端连接元数据：XRes 1.2（2026-12-24）

## 范围与冻结证据

本片属于原统一视觉后端的准入研究，不是新的代理、操作入口或已交付的 Linux 屏幕驱动。基准 `e3a74c631aae33003415c6870e574a9411a30f6c`；独立准备分支 `prep/x11-single-window-xres-metadata-20261224`。冻结源与测试 `c6ff9d0ec226bf145323f38e92ef902ddbe129d0`：

- `desktop/dsh_visual/x11_client_metadata.py` blob `b7255a10a1ead71a8ca88cee2201b84df6b0c934`。
- `desktop/dsh_visual/test_x11_client_metadata.py` blob `a0af38b2569393b35ecea414496a99d6bf0e3bf3`。
- 仅增加纯元数据形状检查及定向测试，未接 `Platform.open`、`ForegroundScreen`、Host、生产权限、X11 legacy 或任何实际 Display；未调用设备、屏幕、输入、模型或真实用户桌面；不修改真实首验 3ffa，不改 TASKS 颜色。

**结论：现阶段不能从 XID、窗口标题、`_NET_WM_PID` 或 XRes PID 直接构造真实受信 Surface owner/generation。** XRes 给的是服务器所记录的客户端连接身份的一部分；不是窗口存在证明、实际绘制者、当前应用进程、用户物理选择、窗口代际证明或输入权限。此片不返回 Surface 或授予任何操作。XWayland 只涉及其实际 X11 资源，不代表原生 Wayland 窗口；后者的单窗 Portal 证据是另一明确受限后端，不能互相冒用身份。

## 已读上游与原代码，可复用的是边界而非整库

| 固定来源 | 实际行为、可用性及缺口 |
|---|---|
| KouWen `desktop/control/x11.py`、`desktop/dsh_visual/__main__.py` | legacy 直接 DISPLAY，拒明确 Wayland，根窗口 get_image 加几何/聚焦，兼有 XTEST 输入；没有可核的选定窗口客户连接及代际。原 `Platform.open` 仍仅允许已经定义的 Win/mac 路径。禁止把 legacy 全屏后裁或输入直接接入。 |
| KouWen `desktop/qa/owned_xvfb_window.py`、`private_fixture_x11.py`、`owned_window_readback.py` | 仅在自己隔离开设的 authenticated private Xvfb 中，可靠知道创建窗口的进程，并核验自己创建的目标生命周期；FocusOut、Destroy、Unmap、Reparent、Configure 等使旧见证退役。自有窗口才 redirect、取 named backing pixmap；前后见证一致才收图。observation_only 禁 Xtst 和输入，仍是主动创建/映射/绘制/聚焦自有窗的 QA，不能当现有真实陌生窗口只读后端。保留精准身份、前后核对、fail closed 的设计。 |
| [Freefall 67d3757 X11](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/clients/linux/src/x11.rs) 与 [windows.rs](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/clients/linux/src/windows.rs)、[proc.rs](https://github.com/walidboulanouar/freefall/blob/67d375713405aab12cea4bc5eadab121d822af71/clients/linux/src/proc.rs) | named Composite pixmap 而非根窗口截图，是值得继续审验的方向；但源码从客户端自报 _NET_WM_PID 起算进程代际，选择 WM frame，主动 redirect/clear_area，并明确重定向初始 seed 可能含遮挡者像素；Damage bounding-box 并集覆盖不证明每个像素已被可信目标重绘。不得作为此处的只读/无外窗泄漏证明。proc starttime 可用于已真实建立身份后的退役，不追溯证明创建者。 |
| [NVIDIA NOCA 0807956 Linux X11](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/platforms/linux/x11.py) | 393–396 明确拒 Wayland，835–838 ImageGrab bbox=None 后裁，1094–1098 _NET_WM_PID 及进程代际；同样不能满足只读单窗归属。保留独立重绘等待/限时及安全退役经验，禁止搬全根采集或扩大到 XWayland。 |

原始 MIT 项目代码不搬上游许可证；只阅读 Freefall (MIT)、NOCA (Apache) 及 X.Org/Python-Xlib，不复制/重新分发第三方实现，没有引入新依赖。

## XRes 实际协议、库与服务器的区别

- [X.Org FAQ](https://www.x.org/FAQMiscellaneous/) 与 [Resource 协议](https://xorg.freedesktop.org/archive/current/doc/resourceproto/resproto.txt)：客户端自报 PID/主机并非可靠身份；XRes 1.2 QueryClientIds 的 ID 允许资源号作为客户端筛选、零为通配，bit1=ClientXID、bit2=LocalClientPID。合法远程或未知连接可以没有 LocalClientPID。协议允许回复 spec 使用相应资源号，**本片专门要求已核对的 X.Org 21.1.12 实现形状，非任意 X server 通用通路**。
- 实读官方 [xorg-server-21.1.12 源发布包](https://www.x.org/releases/individual/xserver/xorg-server-21.1.12.tar.xz)，所下载 archive SHA256 `1e016e2be1b5ccdd65eac3ea08e54bd13ce8f4f6c3fb32ad6fdac4e71729a90f`（内容固定记录，不声称签名安装验证）。`include/resource.h:88–101` 为 29 位 client/resource 编码及动态 RESOURCE_ID_MASK；`dix/dispatch.c:3717–3718` 用实际资源 base/mask 写 connection setup。`Xext/xres.c:457–517` 返回 clientAsMask，XID 条目 length0，本地 PID 条目 length4（字节）；536–556 从请求资源 ID 查 CLIENT_ID，只查客户端索引，**不核实该具体资源存在**。严格匹配该服务器布局；不自动重解猜测不同服务器布局或字节序。
- `os/client.c:94–112,384–398,452–460` 连接建立时确定/缓存 PID；`os/access.c:1192–1199,1246–1255` 本地连接凭据、Linux SO_PEERCRED。已有 socket 可以继承、转让或经本地代理，进程可能退出、PID 重用或有不同 namespace，XID/client slot 也可能重用。不能从当前 /proc 或新 pidfd 倒推缓存 PID 的历史身份；亦不能把该 PID 称为当下窗口像素的作者。
- 原锁 `desktop/dsh_visual/requirements.txt` 已有 python-xlib==0.33（Linux）。实读 [res.py 0.33](https://github.com/python-xlib/python-xlib/blob/0.33/Xlib/ext/res.py) blob `f2c4e9feb6a65f1671ddc7fcd8eb1d553422ba94` 与 [protocol/display.py](https://github.com/python-xlib/python-xlib/blob/0.33/Xlib/protocol/display.py) 1042–1043；实际 QueryVersion、QueryClientIds 回复及 connection setup resource_id_base/resource_id_mask 字段。锁库返回 DictWrapper、ids 列表、row.spec(client,mask)、row.value list；SizeOf(value,4,4) 以字节表示长度。**该库 SizeOf.parse_value 使用 length // 4**，原始畸形 value length/额外字节可能在库内已不可见；本组件只核解析后 shape，不是完整 raw wire parser，也不是不可信 X server 协议安全校验。

### 小契约（默认无调用）

`XResSelectedQuery.from_replies(...)` 仅接受精确 1.2、已解析的同可信 connection setup，动态连续低位 resource_mask、实际 root id/目标 resource id；拒绝零、root、观察者自己的 client、无客户端部分或 server-reserved bits。调用者未来必须证明同实际可信连接和此时真实选定资源。只产生一个 specs 元素，精确目标 XID + 两 bit (mask3)，不扫描所有客户端，不补查属性。

decode 必须恰好两条分开的 spec，按当前资源 mask 算得同一客户端 base：mask1 空 value，mask2 唯一正的 signed-32 PID；拒错 client、重复/组合/缺失 mask、缺 PID、bool、辗转求 PID、无法解析/不支持版本。返回惰性的 `XResConnectionObservation(resource_xid,client_base,connection_pid)`，没有 owner/generation/许可。既不是实际 X window 存活证据，也没有校验真实服务器/连接真实性和未来 target lifetime；未证明这些前不消费至原输入或捕获接口。

## 实际验证与边界

本轮只离线运行 7 个纯元数据字段测试和 2 个**真实现锁 Python-Xlib codec 对合成协议字节**测试，**9/9**，0.004s；版本回复实际解析、精确 16-byte 单资源请求实际编码、实际 QueryClientIds reply 解析合法/wrong client/mask/count/PID，再检查应用层结果。socket.socket 测试期拦截，DISPLAY/WAYLAND_DISPLAY/XAUTHORITY 清除；connection setup 仍为明确合成字段。未打开 Display、窗口或 Xorg/XWayland/Xvfb，未观察实际 server response，没有像素、实际 PID 归属、系统输入或用户授权实证。

官方 [Python-Xlib 0.33 PyPI](https://pypi.org/project/python-xlib/0.33/) wheel `python_xlib-0.33-py2.py3-none-any.whl` SHA256 `c3534038d42e0df2f1392a1b30a15a4ff5fdc2b86cfa94f072bf11b10a164398`；first import 因环境没有该 wheel 声明的 six>=1.10.0 而拒绝，未进 Display；再以 [six 1.17.0 官方 PyPI](https://pypi.org/project/six/1.17.0/) wheel `six-1.17.0-py2.py3-none-any.whl` SHA256 `4721f391ed90541fddacab5acf947aa0d3dc7d27b2e1e8eda2be8970586c3274` 离线 zip-import 两份精确哈希（未 pip install 或修改项目 requirements）。重现时设置仅两 wheel 加本项目的 PYTHONPATH：

```sh
env -u DISPLAY -u WAYLAND_DISPLAY -u XAUTHORITY \
  PYTHONPATH="/verified/python_xlib-0.33-py2.py3-none-any.whl:/verified/six-1.17.0-py2.py3-none-any.whl:$PWD" \
  python3 -B -m unittest desktop.dsh_visual.test_x11_client_metadata -v
```

B 独立静核精确 c6ff9d0 两 blob，锁库 XRes schema、实际动态 base / bit1/bit2、LocalClientPID 及严格拒绝符合；补记 parsed-shape/raw-wire 与非 X.Org 实现边界。未独立实际 X server/设备测试，不重复声称独立执行。

## 仅后续显式受控 QA 可以尝试的唯一接缝（此轮未执行）

1. 已鉴别的自有私有 Xvfb 两个实际客户端/观察连接；先知真实独立连接创建者及进程代际，再用同实际 XRes1.2 connection setup 对当前存在的精确本地窗口取 client/PID，破坏自报 _NET_WM_PID、错连接及实际资源/客户端退役均 fail closed。验证实际服务器身份、连接凭据/namespace，不以测试前“看起来同 PID”反推旧身份。
2. 建立真实选定 leaf 的独立窗口寿命观察：先订阅实际结构/子结构/聚焦及显示拓扑事件，并在明确本人选择后且每次前后 checked round-trip 验证 exact 目标、mapped/viewable、几何、受信 root/owner 与全部相关 descendant。最窄可先拒任何 descendant、边框、WM frame、宠物/风险窗、自身和系统 UI。Destroy、Unmap/Map、Reparent、Configure、焦点/拓扑变化、外来子窗、连接事件/IO 丢失、进程或资源替换须退役且不可复活；初始客户端连接身份与后来进程代际均有实证才建立 generation，不能填一个数字蒙混。
3. [Composite 官方协议](https://xorg.freedesktop.org/archive/current/doc/compositeproto/compositeproto.txt) 3/3.1：named backing pixmap 是含窗口 hierarchy/border/descendants 的离屏图；remap/resize 可重新分配，旧 named pixmap 在 unmap/destroy 后仍可存活到 free，绝不是后续新画面。下一阶段只从实际已受信、已重定向的精确 client leaf backing 读取，不主动 redirect 既有窗口或 clear/强制 repaint、焦点、输入。至少双自有窗遮挡者像素、可能 seed、resize/remap、foreign descendant、真实像素作者/新帧及精确销毁的独立验证；Damage 或局部覆盖不证明正确图像。不存在可信来源则不抓；不准全根截图/裁切或以非本窗口内容补图。X11 本质的共享 server 及其他已授权 client 绘图/事件能力也不能由 XRes 消除。
4. 原 ForegroundScreen/BoundScreen 只可在真实 owner/generation 证据满足后接**只读** adapter，独立 native 身份前后采样和原短 scope；ready/send 硬拒，不能借此输入。实际用户共享 Xorg/XWayland 的 compositor 归属/界面、风险确认父许可及原输入许可另外验；原生 Wayland 继续单窗 Portal 路线且不把 stream node id 当窗口/输入 owner。未具备这些，继续保持真实 Linux 屏幕/输入关闭，绝不产伪 Surface。
