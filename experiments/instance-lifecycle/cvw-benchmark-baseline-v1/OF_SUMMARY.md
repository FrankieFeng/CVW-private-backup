# Original Forced Fresh：C0 / Arena

| 方法 | OF0 Original Fresh | OF1 +Copy | OF2 +Arena | OF3 +Copy+Arena | Original Reuse |
|---|---:|---:|---:|---:|---:|
| compute.bigNumCal | 272.71 | N/A | 300.26 | 350.50 | 524.87 |
| compute.normalCal | 202.18 | 201.49 | 202.28 | 175.57 | 223.20 |
| erc721.setApprovalForAll2 | 323.25 | 291.75 | 491.26 | 752.15 | 1224.37 |
| erc721.transferFrom | 435.54 | 450.23 | 526.16 | 683.02 | 1164.51 |
| identity.addWriteList | 337.49 | 388.94 | 474.48 | 580.60 | 599.73 |
| identity.isApprovedUser | 396.77 | 459.13 | 508.31 | 665.28 | 881.90 |
| raffle.registRaffle | 442.66 | 402.48 | 546.99 | 628.62 | 1312.68 |

完成 28/28 组：{'VALID': 27, 'RSS_LIMIT': 1}。

指标为 4-node VM-log TPS，归档后的完整四节点目标行数 / 全局最晚 endTime−最早 startTime；Toolkit 现场原值保留于 tool_* 字段。400 唯一 TxID 与正常 1600 VM 行为有效性检查，异常数字仅在 observed_vm_log_tps 保留。

路径保持 Factory→InstancesManager→vmPool→GetInstance/RevertInstance；所有组 FORCE_NO_REUSE=1。C0 仅解析静态 Data 并编译 NoData Module，在原 NewInstance 后、WASI.Initialize 前恢复；不带 Owner/Artifact、不改变原 Store/WASI/补池/丢弃/关闭。运行库仍为原 dcdfa716...。

SHA 优化 N/A：正式路径未见实验性 whole-WASM SHA；移植 C0 删除其身份 SHA，仅使用私有 Pool 中 Module 指针与配置绑定，没有增加 whole-WASM SHA。

OF0/OF1 保留历史 Toolkit Guest；OF2/OF3 使用既有冻结 Arena Guest。两套构件非逐字可重建的同一二进制家族，不能把跨家族差值全部归因 Arena；分别记录 SHA、Gas。Copy 的直接配对是 OF0→OF1 与 OF2→OF3。

OF_POOL_METRICS.csv 为逐节点累计计数（包含部署/初始补池），OF_RESULTS.csv 给出聚合：Get 平均/最大等待、库存最低值、耗空等待次数、创建平均/最大耗时和数量、grow/refill。计数只做观测，不参与容量或补池决策；每秒写一次日志，各组相同。

原始日志、PID/environment、binary/Guest 身份和资源轨迹在 of_pool_copy/raw_logs/。未修改用户 dirty 主工作区，未修 Pool 安全问题，未扩方法、未 bootstrap、未 push。

各组最低库存均为 0，均发生耗空等待。以同 Arena Guest 的 setApprovalForAll2 OF2→OF3 为例，创建均值 3.67→2.36 ms、Get 等待均值 56.75→28.18 ms；plain Guest 的 Copy 并非普遍获益，normalCal/approval/raffle 的 OF1 TPS 低于 OF0。normalCal OF3 低于 OF0，未追加优化。
