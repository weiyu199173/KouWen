# 北京／上海天气预报读回：有限工具准备

## 范围、来源与不扩权

负责人 07:47 最终指定原小黑洞的连续语音委托「三天后北京天气 → 改口明天上海天气」，不是当前天气。主控另负责原 Host / 同一 task/revision/turn / 锁版 DSH 官方工具接线。此切片以可信 main `4d60085e0052a4d7612f11a193a328c19c1c23db` 为基线，限定一项只读工具，不修改 CORE、任务编号、默认网络配置、运行时、原语音、画面、输入或视觉验收，不把城市枚举或固定结果伪装为通用任务理解。此为 4.2 / 2.6 工程准备之一；没有实际用户/真实天气工具/真实模型联合验收。

2026-12-24 读取官方公开文档（仅文档，**实际天气端点调用 0**）：

- [Forecast API](https://open-meteo.com/en/docs)：固定 HTTPS `api.open-meteo.com/v1/forecast`，一次 GET，指定一个 WGS84 近似市中心格点、`daily=weather_code,temperature_2m_max,temperature_2m_min`、摄氏、`Asia/Shanghai`、ISO8601，`start_date=end_date` 指定单日。日天气码为该日最严重的天气状况，非某时刻实测；返回坐标是用于预报的格点中心，而非地理定位或气象站实测。日预报没有模型生成时刻字段，不能由目标日期证实云端预测的实际更新时刻或准确率。
- [Terms & Privacy](https://open-meteo.com/en/terms)：免费接口非商业使用，无需 API key，限制 IP / 应用调用速率（每日少于 10,000、每小时 5,000、每分钟 600）。服务可记录 IP 和查询坐标等，官方描述日志保留 90 天，不宣称远端不留存。此处只适用于非商业个人开发受限测试，**不可作为未来旗舰商业分发默认服务**；商业接入须重新确认许可、费用、用户数据与接收方。
- [Pricing](https://open-meteo.com/en/pricing) 区分免费开发评估与商业订阅；本次不设置付费套餐、密钥或替代端点。
- [上游仓库及数据许可](https://github.com/open-meteo/open-meteo)：API 数据采用 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，真实天气使用处必须标明 Open-Meteo 模型日预报、来源链接、数据许可、预报日期。上游服务端 AGPLv3，并未复制或部署；仅按公开接口自行编写标准库 HTTP 客户端，原仓库 MIT 不改上游许可。

## 组件合同

`desktop/assistant/weather_readback.py`，只允许 `(beijing, 3)|(shanghai, 1)` 对应固定近似市中心坐标（39.9042,116.4074；31.2304,121.4737），不接受任意经纬度、URL、任意日期、用户位置、原始语音/图像、身份、任务文字、密钥或额外 HTTP 参数。城市到边界内固定地点是本次限定测试数据，不替代 DSH 的自然语义理解。真实模式需调用方已有本轮负责人明确授权，并先对精确 task/revision/turn 预留唯一工具发件（组件本身不是授权来源，不保存预算）。默认不联网。

`forecast_weather(city, days_ahead, *, session_date, current, transport=None, allow_network=False, now=...)`：

- `session_date` 是可信宿主在本次会话冻结的北京时间日期（datetime.date），模型工具只可传城市和相对天数，不能给定日期、查询方式或来源。仅允许精确二选一，目标日按冻结基准日 +3/+1 计算。今天以北京时间（UTC+8）认定；会话跨零点或本地时钟变化不默默重算日期，发前和收后拒旧会话。
- `current()` 必须为可信执行方的同一轮实时许可检查且只接受字面 True；HTTP 建连后发出请求前、读块、接收及返回前复核。真实模式仅可信宿主显式 `allow_network=True`、不注入 transport。使用默认验证 TLS/固定源，不读取代理、无 cookie/auth/任意 URL/redirect/retry。每次调用最多一次 GET、3 秒 socket timeout、8 秒读取检查窗口、16 KiB 响应、请求后不复用连接。请求 Cache-Control: no-cache，但不能保证供应商重新生成预测。DNS/阻塞 socket/已发 GET 无法由本组件同步撤回或保证硬截止；宿主必须在改口/Stop 时首先使旧授权失效，拒绝迟到返回并记录真实已发数，不谎称已取消远端日志；此 helper 不自行开启后续请求。
- 本地合成 transport 只能显式注入 `transport(url,current) -> WeatherResponse(status,content_type,body:bytes)` 且仍核对范围/回执；此模式输出 `source="fixture:open-meteo"`，不得作为真实天气回复。网络模式固定 `source="https://open-meteo.com/"`。UI 应根据来源区分真实模型日预报和演练，不允许模拟值冒充实测。
- 成功仅返回 `{city,cityLabel,forecastDate,timezone,minTemperatureC,maxTemperatureC,weatherCode,source}`。格点距指定近似坐标每轴≤0.35°、时区及28800秒偏移一致，daily 四项均只允许一个值且返回预报日期必须精确为目标日，摄氏/WMO code 严格核验，不接受多日期、错日期、错城市、高低温倒置、缺字段、非有限/非法数或 JSON 重复键。模型不能把温度、地点或日期改写成未经核实的其他事实；最终发布仍须再次匹配当前轮并保留来源与日期信息。
- 失败仅固定枚举 `WeatherUnavailable.reason`，无任意服务错误消息、返回正文、私密字段或旧数据兜底。不会自动继续发件、切换其他地理位置/接收方。对方无服务则如实不可核实。宿主发布仍需原 live task/revision/turn、独立预算/Stop 和受影响子任务撤回。

## 可复现实证

```sh
python -B -m unittest desktop.assistant.test_weather_readback -v
```

最终日预报 16/16 通过。合成响应合法北京+3/上海+1、错市及错误格点、错误时区、单位、错日期、多空序列、跨日及年界、错误日Offset、非法数/重复字段/过大响应、默认关闭、错授权、改口回执拒绝；真实 HTTP 客户端边界由本进程合成 HTTPSConnection 验证验证TLS配置、单 GET、固定源、拒 3xx/429/503 不跟随/重发、建连时撤回或零点跨界均零 GET、在途撤回拒回执、不重发、截断/过大/错误编码/异常关闭。首轮当前天气局部 12/12 仅在用户纠正前的本地预备，已由日预报替代、不发布其代码，不作为最终证据。

本轮未进行任何真实天气 DNS/TLS/服务调用，未实际联网验证 Open-Meteo 可用性/服务响应，未使用真实模型或麦克风/图像/输入。合成成功只证明受控协议，**不证明真实供应商可用性、模型语义、自主任务或实时设备体验**。

后续主控把此组件接现有一次真实 DSH 委托、官方工具选择、同根改口/旧回执截断和同一原生简报；须先由独立验证线实证同根且合成数据标演练，真实服务使用范围另经用户批准，以真实原生反馈为准。回滚可移除此切片三个新文件，默认入口未改变、无历史数据迁移或外部状态；已发出的外部请求（若未来批准）不能靠 Git 回滚撤销。
