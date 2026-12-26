# 上游源码锁与旧帧退役预合验证（2026-12-26）

独立候选，以 [a903fbe](https://github.com/weiyu199173/KouWen/tree/a903fbe85f76ce764bd3abddacc1cbfb5d787e9d) 为父，合取 [97166c1](https://github.com/weiyu199173/KouWen/tree/97166c1012266ee42458f0542518627feed7d74e) 的原 BoundScreen 终态修及测试/证据，[2e416ab](https://github.com/weiyu199173/KouWen/tree/2e416ab0f62c9c09a7f53a9bd3bb409045faad0e) 的原上游审计一份。父共同产品基线 8e91511d；两条实际原修改前 blob 与父保持一致，无其它生产差量。未改变 CORE、TASKS、PROJECT-STATUS、P7 软件包、默认 WebP 和授权入口。

- [完整上游源码锁](../../upstreams/README.md) 保留精确 DSH alpha.2 与 Freefall Gitlinks（两个 mode 160000），manifest 2/2 对应真实 upstream commit/tree/LICENSE；禁用 https/file 传输的普通 submodule update 实际跳过两条。云端已取得 DSH 的真实 commit/tree，未完整物化 26526 路径；Freefall a85dec96 已完整物化 1051 tracked paths，0 缺失、clean、39 MiB。两者均未作为运行时执行、安装或默认启动。
- C 原实际软件旧反例与新证据见 [原专项](PREP-FREEFALL-BOUND-SOURCE-TERMINAL-20261226.md)。独立以与本候选生产源/测试完全相同的 C 精确树运行 `PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -B -m unittest -v desktop.dsh_visual.test_native_scope.BoundSourceEpoch`，8/8 通过（0.036s，0 skip）；有意只复核原已验新增 8 例，未重复完整回归。实际原 BoundScreen/ForegroundScreen 与虚构像素、无设备 mock；旧 frame、目标/owner/代次变更、held 抓帧、旧 review 和新 frame 正常都覆盖，不引入额外操作权限。
- 本片不改变现输入释放、未知结果记账、模型或真实屏源边界。官 alpha.2 实物/插件迁移以及 Freefall 官 Linux 捕获库的编译和实际授权接缝均另行验收。未访问真实用户电脑、原音/屏幕、物理输入、实际 API 或官方个人配置；未发布网站、合 main 或签阶段完成。
