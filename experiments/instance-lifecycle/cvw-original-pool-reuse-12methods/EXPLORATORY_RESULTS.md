# CVW Original Pool Reuse — 12 Methods Exploratory Results

## 结论

固定源码基线 `c3e8f2cc1479a11450d61e342a93c3b2416b7cff` 上，仅移除 RevertInstance 中的恒真强制丢弃开关，并通过原始 `Factory → InstancesManager → getVmPool → RuntimeInstance.Invoke → Pool.GetInstance → CallMethod → Pool.RevertInstance` 执行。正式矩阵 36/36 个独立子进程完成，合计 3600/3600 个根调用成功。

这是真正的 **Original Pool Reuse** 探索结果，但不是 CMC、四节点或论文正式结果：它是隔离内存账本上的单链本地 Factory VM 测试，不得把这里的 TPS 称为 CMC TPS。

## Reuse 真实性

- 预检 DEBUG 日志证明同一 Instance UUID 归还后被后续请求再次 Get；hashCal 的 `2abf5422dc1348ea98feed926f0a0a09` 是一例。
- buyNow 预检 8/8 成功：根 exchange Get 8 次，identity Get 24 次，erc721 Get 24 次，证明六个真实 Guest 子调用经过各自原 Pool。
- 正式 Get、Revert、成功归还计数全部相等，丢弃计数全部为 0：`True`。
- 每池初始 create_count=6（1 个 bytecode 验证实例加 5 个库存实例）。只有 normalCal C=8 触发原 grow：currentSize 5→10，createCount 6→11。

## 性能结果

P50/P95/Mean 来自每笔真实 RunContract 墙钟耗时；TPS 是 100 个根调用在测量窗口内的成功数/实际墙钟秒数。完整 Mean、Gas、资源及关闭字段见 `RESULTS.csv`。

| 方法 | C=1 TPS / P50 / P95 | C=4 TPS / P50 / P95 | C=8 TPS / P50 / P95 | C=8 RSS / Threads |
|---|---:|---:|---:|---:|
| compute.bigNumCal | 68.1 / 13.414 / 15.945 ms | 260.3 / 13.308 / 16.368 ms | 336.7 / 21.123 / 25.737 ms | 392.9 MiB / 102 |
| compute.hashCal | 155.5 / 5.303 / 7.270 ms | 597.6 / 5.067 / 7.948 ms | 785.4 / 8.602 / 10.750 ms | 410.5 MiB / 101 |
| compute.normalCal | 13.3 / 73.699 / 81.507 ms | 55.8 / 70.397 / 71.932 ms | 164.1 / 43.837 / 70.745 ms | 393.8 MiB / 188 |
| erc721.mint | 1194.5 / 0.187 / 0.642 ms | 2007.1 / 0.251 / 0.786 ms | 1638.1 / 0.376 / 2.891 ms | 502.8 MiB / 100 |
| erc721.setApprovalForAll2 | 1502.8 / 0.084 / 0.467 ms | 1889.7 / 0.157 / 1.038 ms | 2184.5 / 0.172 / 2.796 ms | 420.7 MiB / 98 |
| erc721.transferFrom | 1396.4 / 0.261 / 0.554 ms | 2371.0 / 0.456 / 1.083 ms | 1840.9 / 0.678 / 3.425 ms | 417.2 MiB / 100 |
| exchange.buyNow | 185.3 / 4.168 / 9.343 ms | 420.1 / 7.169 / 16.227 ms | 475.6 / 14.140 / 22.994 ms | 979.9 MiB / 271 |
| fact.saveAndFindByFileHash | 1300.2 / 0.129 / 0.453 ms | 2246.7 / 0.195 / 0.667 ms | 2234.0 / 0.263 / 3.454 ms | 423.0 MiB / 100 |
| identity.addWriteList | 1742.5 / 0.056 / 0.269 ms | 2233.2 / 0.100 / 0.396 ms | 2529.4 / 0.119 / 0.809 ms | 405.6 MiB / 97 |
| identity.isApprovedUser | 1950.4 / 0.066 / 0.339 ms | 3767.7 / 0.102 / 0.459 ms | 2927.3 / 0.108 / 2.814 ms | 423.2 MiB / 97 |
| raffle.registRaffle | 1205.6 / 0.168 / 0.533 ms | 2014.3 / 0.211 / 0.736 ms | 2231.3 / 0.239 / 1.104 ms | 475.3 MiB / 99 |
| itinerary.saveAndQueryHistory | 1296.6 / 0.175 / 0.653 ms | 2375.2 / 0.230 / 0.972 ms | 2641.4 / 0.307 / 0.988 ms | 446.8 MiB / 97 |

## 与参考值的方向性核对

这里只用 C=8 单链 VM 数据做方向性比较；协议、节点数和统计边界不同，不能视为历史表复现。

| 方法 | 参考 TPS | 本轮 C=8 VM TPS | 差值 |
|---|---:|---:|---:|
| compute.bigNumCal | 295.8 | 336.7 | +13.8% |
| compute.hashCal | 769.6 | 785.4 | +2.1% |
| compute.normalCal | 408.7 | 164.1 | -59.8% |
| erc721.mint | 4077.5 | 1638.1 | -59.8% |
| erc721.setApprovalForAll2 | 1590.1 | 2184.5 | +37.4% |
| erc721.transferFrom | 1590.8 | 1840.9 | +15.7% |
| exchange.buyNow | 881.2 | 475.6 | -46.0% |
| fact.saveAndFindByFileHash | 2959.1 | 2234.0 | -24.5% |
| identity.addWriteList | 1346.1 | 2529.4 | +87.9% |
| identity.isApprovedUser | 1410.3 | 2927.3 | +107.6% |
| raffle.registRaffle | 3069.1 | 2231.3 | -27.3% |
| itinerary.saveAndQueryHistory | 2077.0 | 2641.4 | +27.2% |

## 正确性与边界

- 3600 个测量根调用的 TxStatusCode 和 ContractResult.Code 均成功；每笔 Gas、返回值、返回值 SHA-256、RWSet 读写数和事件数保存在 `raw_logs/TRANSACTIONS.csv`。
- 写方法使用隔离内存账本并提交成功 RWSet。tokenId/file hash/phone 使用独立值；transferFrom 预先真实 mint；isApprovedUser 预先真实 addWriteList。
- 夹具没有节点调度器/MVCC 冲突处理，因此并发写只表示 VM/Pool 探索，不代表链上提交吞吐。
- 独立进程按协议默认值初始化 ParametersValueMaxLength=10 MiB；未伪造历史 CMC 配置。

## 资源与异常

- 每方法独立 systemd 子进程：MemoryMax=1536 MiB、MemorySwapMax=0、TasksMax=300、RuntimeMaxSec=120s、RestrictAddressFamilies=AF_UNIX、NoNewPrivileges=yes。
- 正式峰值 RSS 979.9 MiB（exchange.buyNow C=8）；峰值线程 271（exchange.buyNow C=8）。
- buyNow 预检在 TasksMax=160 和 220 时因 Wasmer/WASI 创建线程 EAGAIN 中止，现场保留。TasksMax=300 时峰值 267，预检和正式运行正常。这是原始资源行为。
- 全部正式进程均在上限前退出；CloseAllVmPool 返回、Pool goroutine quiet、PID 消失全部成立：`True`。
- Reuse 未复现 forced-discard 已知的 addInstanceC 关闭后阻塞，因为成功实例没有进入异步丢弃/补池路径。

## 身份与模式

- 固定原始提交：`c3e8f2cc1479a11450d61e342a93c3b2416b7cff`
- 实验前审计提交：`5c812b24434b9b2980464642959d15408c0ade29`
- 测试二进制 SHA-256：`5f6818263dedff099a1547faa0dde3d75ccad91a8852235d75c1495198bcc2f3`
- PATCH.diff SHA-256：`64560289e9da8304664e286b90c03c0a2bc46d87d0ec90317cbe79cef36dc1f9`
- Patch 只改变恒真开关并加入观测计数/DEBUG 日志；vm_bridge.go 仅打印原代码会覆盖丢失的 cross-call 错误，不改变返回或控制流。
- Original Pool Forced Fresh：未做正式性能矩阵；灵活策略模式：未运行。未使用 safe.runtime、nodeFreshRuntime、acquire47、Controlled-Reuse 单槽或新 Pool。

## 证据

`RESULTS.csv`、`POOL_TRACE.csv`、`RESOURCE_TRACE.csv`、`raw_logs/TRANSACTIONS.csv`、`raw_logs/<run>/` 和 `PATCH.diff`。
