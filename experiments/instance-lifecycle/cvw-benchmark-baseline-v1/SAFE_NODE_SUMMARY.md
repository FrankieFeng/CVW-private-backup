# Safe Fresh 四节点（累计预算可配置）

CM_SAFE_FRESH_ROOT_LIMIT 默认 32；本轮为 0（unlimited）。仅改累计预算，队列/并发、Store、Reset/Stop/Close 与每笔执行逻辑保持原样。PATCH.diff 保存两份执行文件的最小变更。

| 方法 | Original Reuse | Original Fresh | Safe Fresh S0 | +Copy S1 | +Copy+Arena S2 |
|---|---:|---:|---:|---:|---:|
| compute.bigNumCal | 524.87 | 270.88 | 96.10 | 101.72 | 105.93 |
| compute.normalCal | 223.20 | 144.02 | N/A | N/A | N/A |
| erc721.setApprovalForAll2 | 1224.37 | 418.80 | 303.93 | 321.71 | 488.07 |
| erc721.transferFrom | 1164.51 | 418.63 | 248.39 | 276.06 | 304.90 |
| identity.addWriteList | 599.73 | 261.58 | 226.26 | 234.13 | 254.84 |
| identity.isApprovedUser | 881.90 | 297.58 | 236.01 | 240.27 | 254.56 |
| raffle.registRaffle | 1312.68 | 304.43 | 229.61 | 258.37 | 285.05 |

已完成 21/21 组；状态：{'VALID': 18, 'ABNORMAL_REPLAY': 3}。

TPS = 四节点目标 VM 行数 / (全局最晚 endTime − 最早 startTime)。使用归档后的完整日志按原 Toolkit 公式复算；现场异步日志读取的原始数值另保留于 tool_vm_rows/tool_vm_log_tps 和 toolkit.log。该值为 4-node VM-log TPS。

successful_tx 为四节点目标 VM 均成功的唯一 TxID 交集，配合交易池排空及块提交日志检查；不冒充额外逐笔链查询。RSS 单位 KiB，threads 为单节点峰值；Store/Instance/pending 为四节点正常关闭后的计数汇总。逐节点 Gas 和生命周期见 safe_node_unlimited/NODE_LIFECYCLE.csv。

原 32 上限失败样本完整保留在 safe_node/；本轮身份、PID/environment、WASM SHA、配置及日志在 safe_node_unlimited/raw_logs/；二进制身份在 build_manifest.json。冻结 B0/B1/B2 Guest 未变；Original 的历史 Toolkit Guest 独立。未扩方法、未 push。

normalCal S0/S1/S2 分别出现 1912/1956/1829 条 VM 记录，故主表 N/A；观测 TPS 留在 observed_vm_log_tps。所有组 Gas 一致、关闭计数配平、pending=0；峰值 RSS 2.64 GiB，单节点线程峰值 31，无 OOM。
