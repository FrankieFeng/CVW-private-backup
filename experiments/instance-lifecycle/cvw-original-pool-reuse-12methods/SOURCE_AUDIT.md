# 固定源码与原 Pool 审计

证据均以 c3e8f2cc1479a11450d61e342a93c3b2416b7cff 为基线。完整编号摘录见 audit/SOURCE_EXCERPTS.txt（展示摘录规范化行末空白，原文件字节身份以 SHA／Git blob 为准）；205 个选定源码／依赖清单／Native／Guest 文件的 Git blob 与工作区逐字一致，见 audit/BASE_FILES.csv。该数量是指定关键文件集，不是宣称扫描仓库所有文件。

## 原调用链与根／子调用

相对目录 `chainmaker/chainmaker-vm-wasmer/`：

| 层次 | 文件与位置 | 源码事实 |
|---|---|---|
| Factory | vm/v2@v2.4.0/vm_factory.go:393 | 通过注册的 vmInstancesManager.NewRuntimeInstance 创建 Runtime。 |
| Manager | vm-wasmer/v2@v2.4.0/vm_instances_manager.go:43/62/91/107 | 原 InstancesManager.getVmPool 按合约名＋版本缓存 Pool；不存在时 newVmPool 后 grow(defaultMinSize)。 |
| Runtime | runtime.go:44/87/92/121 | 原 RuntimeInstance.Invoke，根和子都 GetInstance，再调用 SimContext.CallMethod。 |
| 归还 | runtime.go:89/94、vm_pool.go:665 | 根和子均 defer RevertInstance；注释称子调用 NewInstance，但实际 NewInstance/CloseInstance 已被注释。以执行代码为准。 |
| 真子调用 | vm_bridge.go:378；vm/v2@v2.4.0/tx_sim_context.go:934/1002 | Host CallContract 经 TxSimContext 再进 vmManager.RunContract，必须执行下游真实 Guest；不接受模拟返回。 |

此为静态路径，当前没有本轮 coverage／事件或 Instance 身份轨迹。

## 强制丢弃与历史

`vm_pool.go:666`：

```go
if true || p.shouldDiscard(instance) {
    go func() {
        p.CloseInstance(instance)
        p.removeInstanceC <- struct{}{}
        p.addInstanceC <- struct{}{}
    }()
} else {
    p.instances <- instance
}
```

因此固定快照是 Original Pool Forced Fresh：先取库存实例，执行后异步销毁／补池；不是每笔 Invoke 同步创建的 Fresh，也不是新架构。

CVW 的 `git log --all -S 'true || p.shouldDiscard'` 将引入该文字的最早平铺记录定位为 c3，提交时间 2026-08-10T14:56:39+08:00；提交者字段 root 不能证明实际编辑者。

c3 的父提交中 `chainmaker/chainmaker-vm-wasmer` 是 gitlink `dc8be53a8d40dcfbd343869a340fa810387eba1b`。该对象在 CVW 对象库不可读，但在本地独立 `chainmaker-vm-wasmer` 仓库可读。直接 `git show dc8be53:vm-wasmer/v2@v2.4.0/vm_pool.go` 证明其 Revert 在 645–660 行使用 `if p.shouldDiscard(instance)`，健康实例回库存；discard 顺序为 remove→add→Close，和 c3 的 Close→remove→add 不同。

独立仓库路径追踪可追溯到 cb7af9a7（2025-08-05T01:15:17+08:00，v2.4.0_wasmer6.0.1），且其历史没有找到 literal true 的引入。**这是本地可访问 Git 的证据边界；强制 true 的真实修改时间与来源仍未知，不能断言 2026-08-10 正是实际编辑日期。** dc8 只用来溯源，不替换本轮冻结的任何执行文件。

## 同一快照切换两种模式：候选而非已实现

成功实例路径的最小策略表达式可写成 `forceFresh || p.shouldDiscard(instance)`：forceFresh 为真保持 c3 discard，为假进入原归还分支；共用原 Manager、Pool、Gas、Guest、容量和后台机制。

但本轮没有应用该表达式，因为仅这样切换会违反异常实例隔离要求。不能把 `forceFresh=false` 当作完整可执行方案。两份空 diff 明确没有实施开关，没有构建出 Reuse 二进制。

## 必须先解决的错误回收事实

1. `defaultDiscardCount=10`（vm_pool.go:40），`shouldDiscard` 只判断 `instance.errCount > defaultDiscardCount`（1206–1207）。第一次异常后即使 errCount 已变为 1，原规则也不丢弃。
2. Runtime 的 recover defer 在 runtime.go:62 注册，Revert defer 在 89/94 后注册，sc.removeCtxPointer 在 112 注册。Go defer 逆序执行；panic 时会先清上下文、再 Revert、最后 recover 中 errCount++。打开复用后，实例可能在错误标志更新前已归还。
3. runtime.go:121 的 `err := sc.CallMethod(instance)`，在 130 的 `gasRemaining, err := getGasByExport(instance)` 中重用同一作用域 err。若 Guest 返回错误但随后 GetGas 成功，则后面的 err 不再代表原 CallMethod 错误。日志会记录先前错误，但业务失败分支不一定据此触发。具体 Trap 的导出后续能否成功需要动态证据；本轮未注入 Trap，不断言已观测错误交易被接受。
4. init/upgrade 失败会 CloseAVmPool，与已有 Revert defer 和后台任务仍有时序耦合。

必须保留原 shouldDiscard 条件，也必须在归还前可靠排除 Trap、panic、Gas 导出异常和其他执行失败。禁止弱化为“只有失败次数超过阈值才算异常”，也不能先归还再由外部 Harness 发现失败。对这些事实本轮只报告，没有擅自改错误处理、增加锁或修改 Gas。

## Store、WASI、Module 与后台机制

| 项目 | 固定快照事实 |
|---|---|
| Store／Module | newVmPool 创建同池共享 Store、编译并保存 Module；不同 Instance 用该 Module/Store。Manager 按 name_version 复用 Pool；不是 Instance 自身复用证据。 |
| WASI | 每实例借 WASI env；CloseInstance 后进入带 mutex 的 freelist；上限 10。freelist 命中只证明 WASI 环境复用。 |
| 容量 | min=5、max=10、change=5；instances 为容量 10 的 channel。 |
| 首次创建 | newVmPool 先建一个验证实例并 Close，再启动 refresh；Manager 随后 grow5。 |
| 获取 | 库存有货立即取；空池启动 goroutine 发 applySignal 并阻塞等库存。 |
| grow | currentSize<5，或可增5且 applyGrowCount>100／平均延迟>10ms。grow 实际创建并入队。 |
| refresh | Timer 12小时；apply／remove／add／reset／close 事件也会驱动维护。短测试不触发 Timer 不代表后台停用。 |
| 错误创建 | grow 忽略 newInstanceFromModule 的 error；newVmPool 在完整检查之前使用验证实例。是静态异常路径，不是本轮动态失败。 |
| Native | 默认 cgo.go 链接 packaged linux-amd64 libwasmer.so；SHA dcdfa7164c58856f6e0c01597fd52c9a4c5f7da772751e3a874f7333612c3db9。未加载库，未声称本轮运行时 maps 已确认。 |
| Finalizer | Store／Module／Instance 等 wrapper 有 Go Finalizer；单 Worker 并不自动消除与 refresh/grow/Close 的交叠。 |

## 退出与旧证据

`close()` 只关闭 closeC；refresh close 分支关闭库存实例、Module、Store，然后返回。CloseAllVmPool 不 join 已启动 Revert；StopVM 直接返回 nil。源码不能证明关闭已排空。

读取旧实验 original-cvw-pool-diagnostic 的 console.log:135–144，可见其 c3 原 Forced Fresh 在 hashCal 成功后，refresh 已退出而 Revert goroutine 卡在 addInstanceC 发送。原失败记录完整保留，本轮没有重跑、复用为新样本或修改关闭协议。

即便只测试 Reuse，异常丢弃仍会触发同一后台协议；不能凭少量健康实例命中证明所有退出路径安全。本轮预检未放行，Fresh 更未启动。

## 历史 TPS 的可确认范围

冻结 vm_factory.go:432–438 在 runtimeInstance.Invoke 前后记录 UnixNano，并输出纳秒起止及六位小数秒数。窗口包含 GetInstance 等待、SetGas、CallMethod 及 defer Revert 的同步部分，不包含此前 NewRuntimeInstance／初建 Pool，也不等待异步 Close/grow 排空。

历史 toolkit 的 getLastTimestamp 明确读取该日志，因此“本地历史统计工作流使用 Invoke 时间”有直接源码证据。现存旧报告还记录过用户与王浅秋的口头确认；这属于转述线索，不能代替本表的逐行原始批次证明。两种具体 TPS 公式和其差异见 PROTOCOL.md。
