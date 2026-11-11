# 协议审计与待执行设计

状态：**DRAFT / NOT RUN**。未确认历史表对应配置／入口，且原 Reuse 错误实例回收不满足条件，因此不填写正式重复次数、并发度或每节点交易数；不默认采用“4×1000”。

## 找到的本地工作流

`chainmaker-test-toolkit-master/readme.txt` 的“cmc测试”写的是 build_release.sh → cluster_quick_start.sh normal → go run test.go，而非仅凭名称就认定为 cmc parallel CLI。

当前 example/test.go → parallel.ProcessPressureTest → InitBeforeTest/InitConfig。`process_pressure.go:37–40` 按 ThreadNum>0 选择并发统计，否则顺序；Init.go:293 将 YAML thread_num 除以 Clientslen。当前 clients.yml 的 node_num=4，SDK1–4 连到 chain1 的 localhost:12301–12304；当前 const_config 是 compute.normalCal / loop_num10 / sleep_time10 / thread_num4，即内部每客户端 ThreadNum=1。它是候选配置，未绑定到目标历史表。

已找到 `chainmaker-go/scripts/prepare.sh`、build_release.sh、cluster_quick_start.sh、test/start_four_node.sh。后者显式启动 org1–org4，前者遍历 release 目录；不能只看脚本名字认定是目标批次的节点参数。脚本未执行，未触碰原 release/ledger。

## 两种历史公式的直接源码

路径：toolkit/chainmaker-performance-test/parallel/parallel_claim.go。

| 入口 | 公式 | 含义与局限 |
|---|---|---|
| normalTPSTest:730，计算805–809 | ΣN_node / (Σ Invoke_ns_node / 1e9) | 平均 VM 执行时间的倒数，含窗口内等 Pool 的时间；不是提交吞吐。 |
| ClaimTPSCTPSWithSub:553，计算693–697 | ΣN_node / ((max end_node − min start_node)/1e9) | 多节点 VM 执行事件发生速率；包括同 TxID 在各节点的重复执行，不是唯一交易提交 TPS。 |

两个入口均调用 getLastTimestamp:133。该解析器固定匹配 vm_factory.go:438、跳过每文件第一条匹配、先在179行累加分母再筛目标方法，成功过滤被注释；没有本批次过滤或唯一提交去重。另一 Map 版本有不同过滤，不在这两条调用链内。只归档最后结束节点的 system.log，无法由单份快照恢复四节点总量。

原公式必须原样保存并标注局限；未来另做同一批次一致筛选的统计，不能静默修正后宣称逐字复现历史脚本。历史两种公式应分别保留输出，明确哪一种得到过原作者／原始日志确认。

## 未来 A：客户端提交指标

每个方法独立运行，冻结节点、客户端版本、参数与发送策略；部署／init／预热在测量窗之外。保存每次请求的原始 payload、TxID、发送／响应时间、重试、错误及链上收据。

- 窗口：单调时钟从正式批次第一笔发送开始，到本批次所有请求获得最终状态或明确超时为止；失败和超时占用窗口，不能删去慢交易。并行保存原始墙钟时间以关联节点日志。
- 成功分子：本批次在账本中确认成功提交的唯一 TxID，重发或四节点执行不重复计数。顶层状态码与合约返回码均须成功，保存区块高度、收据和提交依据。
- `CMC_success_TPS = unique_success_committed_TxIDs / wall_seconds`。
- 单列 attempted、submitted、successful、failed、timeout、unresolved；窗口未完成或没有本轮提交时 TPS 留空。
- QUERY/get 不提交账本；isApprovedUser 若采用历史查询方式，报告查询响应数／秒，提交 TPS 为 N/A。若统一改为 invoke，必须明确披露是新协议，不能称原样复现。

## 未来 B：每节点 VM 指标

不移动 vm_factory.go 中 Invoke 起止位置。每条保存 node、TxID、attempt、depth、contract、method、start_ns、end_ns、duration_ns、result_code；纳秒差是主原始值，不用六位小数反推。

每节点独立报告根 Invoke N、成功／失败／缺失、耗时列表与总和；子调用单列，避免根窗已含子调用又重复累加。`VM_cost_rate_node = N_root / (sum(root_Invoke_ns)/1e9)`；如果并行报告四节点合并成本率，明确是合并 VM 样本，不是链上交易数。不能相加各节点 TPS 当提交 TPS。

正常重执行保留；只删除采集器重复读到的完全同一日志事件，并保存去重依据。原日志缺 depth／attempt，正式采样前需要只观察的事件字段证明边界，其扰动单列；本轮未插桩也未填补这些缺失。

## 阶段二预检顺序与准入

仅使用原 Pool，先 hashCal，再 mint，再 buyNow。正式前必须：

1. 在同一源码构件中定义并冻结 Reuse 策略，原 Factory→InstancesManager→getVmPool→Invoke→GetInstance→CallMethod→RevertInstance 全链动态证实；不能手工 new Runtime 或模拟子调用代替。
2. 先解决异常实例在 Revert 前可靠识别的问题；保留原 shouldDiscard 并保证 Trap／panic／错误实例不归还。当前仅删 true 不合格。
3. 真实 Instance UUID 与 native 身份相结合，逐笔记录 Get/Revert 和过去成功执行次数。库存初始为5，至少要观测同一已执行 UUID 再次借出，不能把前五个全新库存命中当复用。
4. 每笔核验 Gas、返回、RWSet、事件及账本；buyNow 六个真实子调用全路径和状态效果必须相符。不得假返回值或重用其他轮收据。
5. 限定预检预算，保留超时／资源峰值／后台任务栈；任何正确性、安全、资源异常立即停止，不扩大负载。
6. 测量 Pool容量、库存、grow、归还任务和关闭状态；记录 CloseAll 返回与最终任务退出的区别，不能以进程退出代替排空证明。

## 阶段三与 Forced Fresh

只有三个方法独立预检全部通过、且历史配置与公式差异已输出并按明确协议处理，才开展12方法正式样本。每方法使用合法初态和输入，单独统计；重复次数不能借用其他内存压测参数。

Reuse 正式完成后，Forced Fresh 才能有独立预检；若 addInstanceC 发送阻塞或 refresh 退出后后台任务仍在，立即停止对照。禁止修关闭逻辑、加锁、改 Owner 或关闭后台任务“救活”结果。现有旧失败仅作风险证据，本轮没有重跑 Fresh。
