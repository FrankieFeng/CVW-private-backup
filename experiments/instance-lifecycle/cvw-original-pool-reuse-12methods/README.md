# CVW Original Pool Reuse — 12 Methods Benchmark

## 2026-11-12 目标变更后的最终状态

用户随后将目标改为“隔离环境中的原始 Pool Reuse 探索”。该任务已经完成：12 个方法分别在并发 1、4、8 下运行 100 个根调用，共 36 个独立受限子进程、3600/3600 个根调用成功。结果入口为 [EXPLORATORY_RESULTS.md](EXPLORATORY_RESULTS.md)，结构化数据见 `RESULTS.csv`、`POOL_TRACE.csv`、`RESOURCE_TRACE.csv` 与 `raw_logs/TRANSACTIONS.csv`。

本轮是单链本地 Factory VM 探索，不是 CMC、四节点或论文正式实验。Forced Fresh 与灵活策略均未做正式矩阵，也没有混入结果。

## 2026-11-11 只读审计记录

以下内容保留目标变更前的审计结论，仅用于说明为什么采用隔离本地 Factory 协议；其中“未运行”的说法不代表 2026-11-12 最终状态。

当时结论：**完成第一阶段只读审计，停在协议与错误实例回收检查；未启动 Reuse 预检、12 方法正式采样或 Forced Fresh 对照。** 按照当时“原 CMC 配置／TPS 公式不能确认时先输出差异清单”的要求，交付下列证据和待确认项。

- 固定源码：`c3e8f2cc1479a11450d61e342a93c3b2416b7cff`。
- 独立分支：`experiment/cvw-original-pool-reuse-12methods`。
- 独立 Worktree：`/home/frankie/mygitprojects/.worktrees/cvw-original-pool-reuse-12methods`。
- 本目录外没有修改、没有覆盖历史实验、没有启动节点／发送交易、没有 push。源码开关没有应用，`audit/execution.diff` 和 `audit/strategy.diff` 均为空。

## 九项必答

| 问题 | 本轮可支持的回答 |
|---|---|
| 是否真正调用原始 CVW Pool？ | 静态确认该调用链在冻结快照中存在；本轮动态调用 0 次，不能写成已经运行通过。 |
| 是否真正复用了已执行 Instance？ | 尚未验证。快照的 literal true 强制丢弃；不能把 Module 或 WASI 缓存命中当 Instance 复用。 |
| 测试是 CMC 还是直接 VM？ | 本轮只有离线源码、Git、配置和 WASM 导出段审计；两种动态测试均未运行。 |
| TPS 如何计算？ | 找到历史工具的两种实现：N/ΣInvoke 时间与 N/VM 日志首尾跨度；该表对应入口未知。未来 CMC 唯一成功提交／客户端墙钟和每节点 VM 指标须分开报告，见 PROTOCOL.md。 |
| 12 方法各成功多少笔？ | 全部未运行，提交／成功／失败／Invoke 数均 0，时间和 TPS 留空。RESULTS.csv 是覆盖状态表，不是实测样本。 |
| Gas 和业务状态是否一致？ | NOT_TESTED。没有借用旧轮成功收据，没有把“函数导出存在”当业务通过。 |
| 与王浅秋参考值差距多少？ | N/A。只有用户给定参考值，未生成本轮数值，不能计算倍率或差距。 |
| 哪些差异可归因，哪些未知？ | 已证实：源码强制 Fresh、两种历史公式、配置并非 1000 笔、两套原 WASM 不同；这些差异的性能贡献和与目标历史表的关系均未量化。 |
| Pool 是否正常关闭及排空？ | 本轮未执行关闭；不能认证。源码无 join，旧轮有强制 Fresh 的 addInstanceC 阻塞证据，属于历史证据，非本轮动态失败。 |

## 第一阶段的决定性发现

1. `vm_pool.go:666` 是 `if true || p.shouldDiscard(instance)`。保留底层 Pool 的两模式切换在结构上可行，但不能简单删 true 后直接测试。
2. `shouldDiscard` 的规则是 `errCount > 10`；panic 恢复的 defer 先注册，因此晚于 Revert 执行。CallMethod 的错误变量还会被 GetGas 调用重写。简单 Reuse 开关不能满足“Trap／异常实例不得归还”。详见 SOURCE_AUDIT.md。
3. 在另一个现存 Git 仓库找回父 gitlink `dc8be53…` 的源码：其正常分支是 `if p.shouldDiscard(instance)`。CVW 平铺历史首次记录强制 true 的提交为 c3（2026-08-10），实际未提交编辑发生的时间、作者未知；不能把平铺日期当原始实现时间。
4. 找到了四节点候选 SDK 配置和集群启动脚本。但现存配置是 normalCal、loop_num=10、sleep_time=10、thread_num=4，不能冒充本表每节点 1000 笔。
5. 固定快照含两套 Guest：VM testdata 与 testdata-instrument。**七个合约的 instrumented WASM 均与本地 toolkit/claim_demo 对应文件 SHA-256 相同**；VM testdata 七个均不同。两套都导出了所需的全部 12 方法。与历史表的对应关系仍须部署记录确认。
6. 本地 12 方法 CMC 脚本用于重复 Gas 检查，isApprovedUser 走 get 查询，不能直接作为 12 方法链上成功提交 TPS 协议。

## 交付与复核

- SOURCE_AUDIT.md：原调用链、错误路径、生命周期和历史溯源。
- PROTOCOL.md：历史公式、配置差异、未来统计与预检门槛；不是已经执行的协议。
- METHOD_MATRIX.csv / INPUT_REQUIREMENTS.csv：12 方法导出、参考值、初态与合法输入要求。
- RESULTS.csv / POOL_TRACE.csv / RESOURCE_SUMMARY.csv：状态表及空运行记录；不造样本。
- CORRECTNESS.md：Gas、返回、RWSet、事件、账本及六子调用检查要求。
- QUESTIONS_FOR_WANG.md / DIFFERENCES.csv：需要找回的历史资料与未解决差异。
- RUN_MANIFEST.json / raw_logs/ / audit/：命令记录、源文件 SHA、Git blob、Guest 导出、外部配置指纹、主工作区前后状态。

仅复核静态证据，不加载 Native 或运行 Guest：

```bash
cd /home/frankie/mygitprojects/.worktrees/cvw-original-pool-reuse-12methods
python3 experiments/instance-lifecycle/cvw-original-pool-reuse-12methods/scripts/audit.py
```

当前下一步需要补齐历史表配置／统计入口，并解决 Reuse 错误实例回收判定与 defer 顺序的冲突。没有将任何替代 Runtime、Owner、受控单槽或新的 Pool 引入本分支。
