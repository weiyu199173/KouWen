# 邪月 · 离线源码分析 MVP

compare 的 status 在两次复验所得完整静态快照相同时为 `same_static_version`，有差异时为 `static_version_difference`。调用方应兼容两个值。公开顶层名称重复，或与模块顶层显式同名写入、导入绑定或删除冲突时，相关文件标为 `ambiguous_public_definitions`，保留声明证据但不推断接口或形态增删。不解析通配导入、条件分支或其他运行时绑定。

`verify` 与 `compare` 的可选 `content_evidence` 仅比较被扫描的 Python 路径和字节，与包含解析状态的静态快照指纹不同。不证明全项目或行为相同。详见[证据对照](https://github.com/weiyu199173/KouWen/blob/54e2aece3c264460c35c49fd105273a4bf97a04c/docs/experiments/G13-XIEYUE-CONTENT-EVIDENCE.md)。

这是独立第四核心的第二块能力，与开源发现入口分开。当前支持**用户明确选定且有权读取的本地 Python 源码**，不是黑盒逆向或目标探测。确认开关不鉴定许可证，也不替代用户的授权判断。

## 能做什么
1. 显式确认后只读所选目录；忽略隐藏文件、缓存与非 Python 源码。清单列相对路径、大小、内容校验值和顶层公开函数、类名和函数的参数名称及种类（静态语法，不显示默认值或注解）。Python 静态解析，不运行、不导入样本，不打印源码正文，不联网。
2. 持有已选目录的身份，从同一个已打开的目录重新读取两遍。两次完全一致且选择仍指向该目录才出静态观察回执；双版本会在扫描前分别固定，并在汇总前再检查。不能把这当作行为测试。文件变化、预算耗尽、权限不足、链接或不受支持平台明确拒绝，不报告已完成。
3. 对两份目录分别复验并输出文件与公开符号、参数形态差分。纯注释变更只记内容变化；语法无法解析时标明接口无法对比，不报成接口已删除。报告的 `runtime_verified` 始终为 false。文件改动可能影响运行行为，需另外验收。

```sh
python -m desktop.assistant.xieyue_source --confirm-source-access verify /明确选定的源码目录
python -m desktop.assistant.xieyue_source --confirm-source-access compare /旧版目录 /新版目录
python -m unittest desktop.assistant.test_xieyue_source -v
```

当前只合入命令行核验。需要 POSIX 的目录描述符与禁止跟随链接能力，已在 Linux 上验证。Windows 不支持时明确拒绝读取，不降级。Qt 窗口、macOS 与 Windows 应用入口不在本次合并范围。两遍读取一致不是文件系统快照；不比较默认值、注解或参数是否必填；从不运行所选代码或测试。
