# Safe Fresh 四节点测试

7 方法 × S0/S1/S2 共 21 组已实际启动四节点并运行 Toolkit test.go。

| 方法 | Original Reuse | Original Fresh | Safe Fresh S0 | +Copy S1 | +Copy+Arena S2 |
|---|---:|---:|---:|---:|---:|
| compute.bigNumCal | 524.87 | 270.88 | N/A | N/A | N/A |
| compute.normalCal | 223.20 | 144.02 | N/A | N/A | N/A |
| erc721.setApprovalForAll2 | 1224.37 | 418.80 | N/A | N/A | N/A |
| erc721.transferFrom | 1164.51 | 418.63 | N/A | N/A | N/A |
| identity.addWriteList | 599.73 | 261.58 | N/A | N/A | N/A |
| identity.isApprovedUser | 881.90 | 297.58 | N/A | N/A | N/A |
| raffle.registRaffle | 1312.68 | 304.43 | N/A | N/A | N/A |

TPS 使用原 Toolkit 的四节点目标 VM 日志数 / 全局 VM 起止窗口。三组均启用 SHA-only；S0 Copy 关，S1 Copy C0，S2 同源 Arena Guest + Copy C0。

21 组均在原安全 Owner 累计接纳 32 次后触发拒绝和重试，按资源规则终止当前组并继续下一组。没有一组完成 400 笔及正常 1600 条 VM 记录，因此 Safe TPS 全记 N/A。未修改 Owner 上限、Runtime、Copy、Arena、Gas 或 Guest。

`unique_tx` 是四节点均观测到目标方法成功执行的 TxID 交集，仅作异常进度；未据此宣称链上提交完成。`peak_rss` 单位 KiB。Gas 是终止前已归档分布的比较；不完整运行即使 Gas 相同也不算通过。

源码、三个 binary SHA：`safe_node/build_manifest.json`。每组 Guest SHA、配置、四节点 PID/environment、binary/native maps、system/panic 日志、资源轨迹：`safe_node/raw_logs/<method>-<variant>/`。

构建使用既有 Go1.25 与 node-step39c 的 quic/qtls 依赖版本、`-checklinkname=0` 兼容旧节点依赖；VM 源码通过 symlink 原样引用 corrected-fresh-37methods。节点环境在完成后停止并恢复前一轮二进制与 native 库。未扩展方法，未 push。
