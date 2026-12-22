# G13 · 顶层公开声明遇显式同名重绑时，静态接口不强行比较

依赖并仅基于 `fd148361fc2ead082207f56fbf9d7fd039e7ead5`；主线对照 `9b338a15e79fbb80d9ae0b3e5545fee0bdef17b0`。继承已固定的根目录描述符和双次采样。独立于 [#109](https://github.com/weiyu199173/xukong-kouwen/pull/109) 的报告视图与 [#115](https://github.com/weiyu199173/xukong-kouwen/pull/115) 的报告适配，没有增加 GUI、真实运行证据或扫描入口。

## 实际改动

原先 CLI 声明输入样例仅作静态比较，重复同名函数/类会放弃接口差分。但同一个模块顶层已存在明确的同名赋值、指定名字的导入或删除时，仍会给出“可比”和看似精确的参数增删。新判断只解析自有/许可 Python 源码 AST，在原有公开顶层函数、异步函数或类声明之外，收集直接模块语句显式写入或删除的名字。直接赋值、解包、增量赋值、有值注解、明确导入名、删除及解析器支持时的类型别名可触发冲突。没有值的单独标注、不同名字、属性/下标写入和嵌套作用域不触发。

发生冲突则复用 `ambiguous_public_definitions`：仍保留文件路径/字节证据和既有明确的声明名；调用形态和对应接口增删不再当成可比事实。不会猜哪个绑定获胜，也不跟随值、模块导入、条件/循环、通配导入、装饰器或动态行为。运行状态始终未验证，报告结构、原始字节的 `content_evidence` 和授权不变；含歧义文件的**静态观察**指纹可能改变，交换报告时应用同一工具版本重新生成。

实现参考 [Python AST](https://docs.python.org/3.12/library/ast.html) 的目标结点和 [Python 名称绑定模型](https://docs.python.org/3.11/reference/executionmodel.html) 的绑定/解绑区分。静态分析无求值、无模块导入、无源码正文或绝对路径输出、无网络、无二进制、无读取目录之外数据。

## 对照与性能

- 主线和依赖父各有 12 类直接冲突、双向 24 个样例误称可比，以及 CLI 输出仍声称形态已知，共 25 个原版断言失败。候选将 24 个正确列为不可比；7 个普通样例保持可比。真 CLI `verify` 和 `compare` 只输出静态证据，含有不可运行标记的固定样例未执行。
- Linux / CPython 3.12：相关组 29/29；新增三个测试 8 次重复共 24/24。固定每版各 120 个自有小文件（60 个冲突、60 个无冲突），两工具分别跑 7 次完整 CLI；原版 120 可比，候选 60 可比 / 60 未核实，原始内容证据一致。用时中位 135.5 和 105.3 ms，范围分别 103.4–193.9、99.0–167.2 ms。测量含启动、扫描、序列化，未控制缓存和输出大小，不宣称性能提升。
- 没有 macOS/Windows 本机或 GUI 验收。后续若加入复杂作用域需另编静态语义规格，不应把这次保守标记变成实际运行兼容结论。

```sh
python3 -B -m unittest desktop.assistant.test_xieyue_direct_name_binding desktop.assistant.test_xieyue_root_identity desktop.assistant.test_xieyue_source desktop.assistant.test_xieyue_content_identity desktop.assistant.qa_xieyue_report_link desktop.assistant.qa_xieyue_runtime_boundary
```
