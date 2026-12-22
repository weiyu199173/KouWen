# 桌宠的本机查询不是一次操作

以 `d891bd14d7d7baf23ada05bb40c58cb2f00db7a2` 为基线。桌宠将 `查看观察简报 lab watch-1 1` 和 `刚才的结果` 标为两类只读查询，不再显示通用的完成状态或成功表情。

- 屏幕识别简报继续区分候选、待核和总数未知。读取不采样、不发出简报，也不证明目标程序已被写入。
- 查询上次结果，仍原样读出无历史、已有核实结果、或未知需先核对。历史结果继续留在本机会话任务核对中，不会因查询变成当前操作回执。
- 不改查询数据、授权、模型和执行器。错误的项目仍需澄清；观察账本无法读取仍报告失败。涉及结果未知时不重试。

```sh
python3 -B -m unittest -v desktop.test_readonly_query_view desktop.test_observation_ledger desktop.test_latest_result_unknown desktop.test_task_review
node --test desktop/pet/tests/test_review_text_feedback.cjs
```

专项用临时 SQLite、合成观察记录、受控 DOM 和替身执行器，未使用真实系统操作、模型或采集设备。
