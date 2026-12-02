# Step53-G · P0-4 和 Bulk Copy

P3 原始目录为 `~/cvw-step53-followups-20261202/step-53-f4-profile/G-P0-BULK-COMBO/`。结果见 [正式逐批](PERFORMANCE.csv)、[语义与身份](CORRECTNESS.csv)、[统计](STATISTICS.csv)、[资源](RESOURCE_METRICS.csv)、[开放环时间线](SUPPLY_TIMELINE.csv) 和 [交互](INTERACTION_ANALYSIS.md)。

## 历史 P0 口径复核

使用 P3 `p3-b-fix01` cohort，两个方法各读取 P0-4 三批和原同批 F4，避开另一个 monitor cohort。正式目标均为 100 笔。ownerOf 另有 100 笔 mint setup 和 1 笔 init_contract，inputSize 另有 1 笔 init_contract。辅助调用均发生在第一个目标窗口之前，成功计数与 Invoke 时间分母只取 100 条目标根收据。

目标和辅助 TxID 各对应唯一消费 UUID，消费后各有一次 Close。历史库存计数为 205/201/201/4 和 105/101/101/4。四个未使用 P0 库存的 UUID 可从「创建集合减有 UUID 的 Close 集合」恢复，数量和 shutdown discarded=4 一致。旧 drain 未逐个打印这四次销毁，此处闭合证据为集合差和计数；G 新增四个 discard UUID 的直接日志并验收。旧池验证实例与常规旧池待用实例另计。历史 `get_p*_us` 是目标请求真实纳秒除以 1000，没有单位错误。新增 CSV 同时保留了纳秒核对字段。[历史复核](raw/HISTORICAL_P0_COHORT.csv)

## 计时和持续供给口径

正式 Invoke TPS 沿用根 Invoke 成功数除以累计耗时。Wall TPS 是成功数除以目标整窗墙钟。每笔 E2E 覆盖提交至原 fixture 的 VM 调用、RWSet 提取、账本提交和哈希完成。P0 Get 只含队列取实例，`_start` 仍在请求到达后运行。正式批计算五批算术均值、样本标准差和 CV，交互以同序号配对区组计算。

开放环的每秒计数来自独立生成器和单 VM 消费者。calibration 用十秒饱和到达，中间窗口的完成速率作为本轮参考。每级 60 秒，最高通过级 300 秒。初始 ready、后续 ready/consume、库存、积压和丢弃分别计数。库存供给的上界不会用满库时的产量直接估计。停止升级阈值包括拒绝、尾段积压、完成速率、持续 empty 或 RSS 接近 2.4 GiB。硬 cgroup 保持 3 GiB / swap 0 / TasksMax 600。无 perf PMU 计数，只报告相同环境下 CPU 时间、阶段计时、温度、频率、内存和积压证据。

## 运行状态

服务 `cvw-step53-g-matrix-01` 按正式短矩阵、开放环顺序运行。原始完整日志留在 P3，主要逐批证据通过 `code/collect-p3.sh` 读取。P3 内用 `python3 -B code/run-p3.py short <new-short-id>` 和 `python3 -B code/run-p3.py open <new-open-id> <verified-short-id>` 复验，避免与活跃服务并发。


## P3 正式短批

18/18 冒烟和 90/90 正式批通过。正式共 9,000 笔目标交易。各配对组收据、输入 SHA、最终账本、实例单次消费及排空一致。ownerOf Gas 为 26，inputSize 四种输入 Gas 为 24。短批最高进程 RSS 448.3 MiB，最多 25 个线程、18 个 FD。每格为五批均值 ± 样本标准差。

### 根 Invoke TPS

| 方法 | G0 F4 | G1 P0-4 | G2 Bulk Copy | G3 组合 |
|---|---:|---:|---:|---:|
| ownerOf | 1454.0 ± 26.3 | 1780.7 ± 31.4 | — | — |
| inputSize 4 KiB | 1498.2 ± 33.3 | 1863.7 ± 23.2 | 1532.7 ± 19.5 | 1864.9 ± 50.6 |
| inputSize 64 KiB | 1418.2 ± 36.6 | 1754.5 ± 44.8 | 1417.9 ± 31.4 | 1808.2 ± 9.0 |
| inputSize 512 KiB | 889.6 ± 26.7 | 1003.9 ± 19.9 | 973.8 ± 16.8 | 1082.0 ± 19.9 |
| inputSize 768 KiB | 722.1 ± 18.6 | 795.2 ± 7.9 | 782.5 ± 7.2 | 863.7 ± 12.1 |

### 目标窗口 Wall TPS

| 方法 | G0 F4 | G1 P0-4 | G2 Bulk Copy | G3 组合 |
|---|---:|---:|---:|---:|
| ownerOf | 769.4 ± 10.0 | 841.2 ± 17.2 | — | — |
| inputSize 4 KiB | 1012.2 ± 20.0 | 1163.2 ± 20.5 | 1028.9 ± 16.8 | 1164.7 ± 30.2 |
| inputSize 64 KiB | 948.9 ± 18.4 | 1079.5 ± 21.1 | 961.9 ± 17.8 | 1100.5 ± 5.9 |
| inputSize 512 KiB | 630.2 ± 14.7 | 686.8 ± 9.8 | 673.9 ± 8.6 | 722.1 ± 10.1 |
| inputSize 768 KiB | 499.1 ± 9.1 | 533.0 ± 4.5 | 524.9 ± 2.5 | 560.3 ± 6.9 |

512 KiB 和 768 KiB 上，G3 的 Invoke TPS 分别较 G0 高 21.7% 和 19.7%，较 G1 高 7.8% 和 8.6%，较 G2 高 11.1% 和 10.4%（配对均值）。4 KiB 上 G3 与 G1 基本持平。64 KiB 的组合收益较小。512 KiB 和 768 KiB 的 E2E P95 分别为 G0 2.190/2.914 ms、G3 2.033/2.692 ms，512 KiB 下单独 P0 的 P95 略低于 G3。

## 固定到达率与持续供给

每档 60 秒。容量固定为 4，生产者为 1。下表以运行器的积压、丢弃、完成率、库存空缺及资源门槛选档。端到端延迟另行保留，因为 G1 的 650/s 虽满足程序门槛，等待 P95 已比前一档高近十倍。

| 方法 | 方案 | 通过档，外部到达/s | Ready/s | Consume/s | 提交至获取 P95 | 下一档／最大尾段积压 | 五分钟验收 |
|---|---|---:|---:|---:|---:|---|---|
| ownerOf | G1 | 972 | 972.0 | 972.0 | 0.991 ms | 1,080/s／74 | RESOURCE_BLOCKED |
| ownerOf | G3 | 972 | 972.0 | 972.0 | 0.994 ms | 1,080/s／256 | RESOURCE_BLOCKED |
| inputSize 512 KiB | G1 | 650 | 650.0 | 650.0 | 12.326 ms | 715/s／256 | RESOURCE_BLOCKED |
| inputSize 512 KiB | G3 | 621 | 621.0 | 621.0 | 1.440 ms | 690/s／256 | RESOURCE_BLOCKED |

Ready/Consume 取第 2 到第 58 秒计数增量除以实际时长。四个通过档的 Get 队列等待 P95 为 0.293–0.299 µs，空库存计数均为 0。超载档也没有空库存，外部请求积压和提交至获取延迟先上升。G1 的 inputSize 在约 585/s 时提交至获取 P95 为 1.263 ms，650/s 时为 12.326 ms。650/s 仅表示本次 60 秒吞吐门槛通过。G3 与 G1 使用不同的校准档位，无法用 621 和 650 推导 G3 真实供给下降。现有证据显示到达速率超过了实际处理能力，CPU、GC、Native 初始化以及采集成本的独立贡献未知。

四个 300 秒档均记录了完整业务窗口、零丢弃、零创建错误、零空库存及 Pool drain。以下为资源验收失败批的诊断计数。

| 方法 | 方案 | 提交并处理 | Ready/Consume 增量 | 最低 Ready | 最大积压 |
|---|---|---:|---:|---:|---:|
| ownerOf | G1 | 291,600 | 291,600／291,600 | 2 | 1 |
| ownerOf | G3 | 291,600 | 291,600／291,600 | 3 | 3 |
| inputSize 512 KiB | G1 | 195,000 | 195,000／195,000 | 3 | 67 |
| inputSize 512 KiB | G3 | 186,300 | 186,300／186,300 | 1 | 2 |

四次 cgroup peak 均为 3 GiB，均未观察到内核 OOM kill。ownerOf 由收尾资源核查标记失败，两次 VM 进程 RSS 峰值约 227 和 222 MiB。inputSize 的两组在 VM 退出后的收据处理阶段被外部监控停止，最后只有 1 个任务，cgroup 的文件类内存约 1.97/1.73 GiB，匿名内存约 0.97/1.21 GiB。采集器将解析后的完整收据保留在 Python 列表，同时原始日志和收据写入产生文件缓存。这解释了 inputSize 在低 VM RSS 下触及 cgroup 上限的现象。ownerOf 缺少同阶段的 cgroup 分类采样，具体组成未知。所有超限批维持 FAILED，恢复的原始时线只用于诊断，长期 TPS 未获完整验收。

## 结论

- 512/768 KiB 下 G3 均超过 F4、单独 P0 和单独 Bulk Copy。两项优化的收益在大参数下可以组合，4 KiB 上 G3 与单独 P0 持平。
- 容量 4 在已通过阶梯能维持 Ready/Consume 平衡。过载先表现为请求积压，本轮没有可用于估计库存耗尽时间的样本。五分钟业务诊断支持同一趋势，资源验收仍未通过。
- 先将长测收据与 UUID 验证改为有界流式处理，保持 3 GiB，再复验两类方法。通过后才值得做小范围四节点验证，现有 P0 语义适用范围仅覆盖两份已验收 Guest，证据不足以扩到 37 方法。

[逐档结果](SUPPLY_TRIALS.csv) · [逐秒库存](SUPPLY_TIMELINE.csv) · [资源汇总](RESOURCE_METRICS.csv) · [P3 采样](raw/p3-g-open-01/live-cgroup.csv)
