# normalCal 单独复测

同一份四组 binary、Guest、原 Pool 与 Toolkit 配置；只运行 compute.normalCal × OF0–OF3 各一次。

单位：4-node VM-log TPS。Original Reuse/Fresh 为 2026-11-12 历史参考，未重跑。

| 批次 | Original Reuse | Original Fresh | OF0 Fresh | OF1 +Copy | OF2 +Arena | OF3 +Copy+Arena |
|---|---:|---:|---:|---:|---:|---:|
| 上一轮 2026-11-13 | 223.20 | 144.02 | 202.18 | 201.49 | 202.28 | 175.57 |
| 本轮单独复测 2026-11-13 | 223.20 | 144.02 | 197.36 | 250.82 | 203.86 | 247.56 |

| 组别 | 成功唯一 TxID | VM 行数 | Gas一致 | 创建平均 ms | Get等待平均 ms | 峰值 RSS MiB | 状态 |
|---|---:|---:|---|---:|---:|---:|---|
| OF0 | 400 | 1600 | True | 9.38 | 1017.07 | 2784.8 | VALID |
| OF1 | 400 | 1600 | True | 7.50 | 884.34 | 2827.6 | VALID |
| OF2 | 400 | 1600 | True | 7.34 | 1108.12 | 2149.3 | VALID |
| OF3 | 400 | 1600 | True | 5.91 | 888.13 | 2254.2 | VALID |

本轮结果只作一次复测观察，不据此宣称稳定收益。保留上轮 Arena/Toolkit Guest 构建及 Gas 差异限制。完整数据见 OF_RESULTS.csv、OF_POOL_METRICS.csv；日志与 PID/environment 在 raw_logs/，旧批次未覆盖。
