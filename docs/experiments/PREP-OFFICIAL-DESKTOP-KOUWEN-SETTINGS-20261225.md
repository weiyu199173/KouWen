# 官方原工作台「叩问」设置页（未安装/未接浮球）

用户 07:01 明确设置左侧 Agent 预设下方增加「叩问」，不再制作小球独立设置窗口。本候选基 4d882d64ee88312186515fe03abd6a154d64b90a，独立包，不改原角色画面、任务界面、官应用或用户实际配置。

## 官方实物证据

主控只读已经校验的官方 Linux 0.4.0-alpha.1 AppImage 实物 ASAR build30555dc7…：
- `@deepseek-ai/dsh-client-ui-settings-general/lib/client.js` SHA256 144448349f3aaa196bdb3c69f9623bbef181cbb891dfb62e8bd34442df10f1bf，原 `settings.section` slot 导航按 order 排序，General order0。
- `@deepseek-ai/dsh-client-ui-settings-models/lib/client.js` SHA256 6d738ab9d85bbd1bf2e9284c6fe0b00ce4c148d02d21af8b9914e9f1452e99aa，Models order10。
- `@deepseek-ai/dsh-client-ui-agent-preset/lib/client.js` SHA256 00286b96d17c02cee5a4fe6188fadac7583486f37615b1ebaa7d30d5c88fd6d9，Agent 预设实际 `ctx.slots.inject('settings.section',()=>ctx.slots.register(... order:20 ...))`；同包实物的 `window.__ModuleLoader__.load({id,factory:require=>{var module={exports:{}};...;return module.exports},meta:...})` 是实际既有 client bundle 协议，React 为原加载器提供。候选同原槽、order21、id kouwen，原框架负责真正导航。
- `@deepseek-ai/schemastery/package.json` SHA256 76fa1fd56a01d6d2297d371e8dcc10209cd95697460f36e79afe72b32b58f4bc 实物 version 3.20.2-alpha.3。候选声明 exact peer。

公开官方同版本 tag e018ed8b99eca2bef24dcd5299146e4e9ab002c4（实际构建 commit 不同，不冒充实际源码）：
- [agent-preset slot L299–308](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/client/ui-agent-preset/src/client/index.ts#L299-L308) blob149757509b149c00217482f50b88e29e46293c5f；
- [官方 settings README L29–53](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/client/ui-settings/README.zh.md#L29-L53) blobc279fd0e664dfa2328b1160c2dd4f395b960ff9c，原 `ctx.configForms.get(entryId)` 共享 accepted mirror，`mutate(ops,expectedRevision)` 保 Host 校验和恢复读取；`whileServed` 原 namespace 生命周期；[原 Host settings](https://github.com/deepseek-ai/deepseek-harness/blob/e018ed8b99eca2bef24dcd5299146e4e9ab002c4/packages/settings/settings/src/index.ts#L304-L334) blob0e6d232335c9e53c5122f09022253fd87c560549 由 loader **entry id** 识别并仅导出 volatile schema/已核值，自动页面可以以原 settings.configure({auto:false},fiber) 撤下，不用并行配置存储。

## 独立候选

`packages/dsh-appearance-settings` 独立标准 bundle row `kouwen-appearance`、MIT、Linux alpha.1。通过正式 `dsh.client` manifest 和原 client module loader 注册官方 Settings section，不另造工作台导航。Page 使用官方 React/原 `Switch`、`Button` design tokens；浮球原 renderer 的四个既有 preference 字段（pet.js 旧 `sessionStorage('xukong-appearance-v1')`），只许 translucency 整数0–100 默认85、intensity整数35–145 默认100、reduce=false、follow=true。原来只在窗口内恢复，不存在可信真实 Host 保存来源；不读取旧 renderer/用户 profile，不自动迁移旧数据。

本候选正式 Config 仅四 scalar volatile schema；官方客户端只读自己的 form、显式 Save 时同 revision 原子 set 四字段，Reset 仅 unset 四键恢复继承值，冲突/失败明确未确认。拒附加字段、旧 revision、未 served、不可写，不提供型号/密钥/任何权限写入口。语音与电脑操控仅文字说明保留位置，不渲染开启控件。本包 Host `kouwenAppearance` service 只提供自身实际已核 volatile 值的只读快照与变更订阅，异常已失效而不是保留旧视觉真值；其 local revision 不冒充官方配置文档 revision/设备状态。原小球 renderer 和实际配对同步**未接**，页面诚实显示已保存偏好不等于浮球改变，实际联动须后续仅传四值、保原系统减少动效/透明及安全状态反馈。无 Key/录音/屏幕/鼠标/任务操作。

## 实际软件证据与未证

```
cd packages/dsh-appearance-settings
node --check client.js && node --check index.mjs
node --test test/settings.test.mjs
python3 -B pack_local.py /tmp/<isolated-output>
```
初原纯6/6（.164秒）；最后与实物 module.exports 协议对齐 6/6（.243秒）。Node VM 执行实际候选客户端 bundle factory，用**合成**官方 Slots/React/configForms/schema builder 替身，确认唯一 slot/id/order、namespace 未服务不装、严格四值/版本修订写、实际候选组件输出的合法滑杆/双开关与未来权限**非交互**、接受/unknown、Host 只读 appearance projection 与失效。真实官方 React/Schemastery/settings doc/GUI 都未运行。原确定性 pack 脚本重用，生成 `kouwen-dsh-appearance-settings-0.1.0-preview.1.tgz` SHA256 7e6b5f9acbc16366a77c2c8e4c596067e90eeccb8d8468345ced9953959b1a8d，tar exact7个文件，权限0644、无脚本安装/Key 或用户资料，未安装/联网。实际 alpha package manager peer 解包、官方用户原生窗口渲染、真实受控保存与重启、实际浮球变化均待分开证据。未改既有官App/原小球、没有实际 API、真实设备、用户配置访问。
