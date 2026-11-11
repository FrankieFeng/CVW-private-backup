# 待向王浅秋核对的资料

仅整理问题，**未发送任何消息或联系第三方**。以具体文件／原始记录为优先，不要求靠记忆确认性能数字。

1. 这12行参考值来自哪份表／PPT、哪一页、哪个日期和批次？是否确实与“四节点、每节点1000笔”属于同一次测量？请提供原表及完整表头。
2. 实际入口是 toolkit 的 example/test.go（Go SDK），cmc parallel CLI，还是 run_testinvoke 的直接VM？节点／VM／toolkit／cmc的commit、补丁与二进制SHA是什么？
3. 该表用 normalTPSTest 的 N/ΣInvokeTime，还是 ClaimTPSCTPSWithSub 的 N/(maxEnd−minStart)？请给出当时 parallel_claim.go 或可复算的四节点原始日志；有没有按成功、TxID、方法、部署或预热过滤？
4. 原 const_config.yml、clients.yml、sdk_config1–4、四节点 chainmaker.yml／链配置、机器分布、CPU/内存/存储、并发、loop、sleep、同步响应、重试和日志级别分别是什么？每节点1000笔是客户端发送数、链上唯一数还是节点VM执行次数？
5. 历史部署WASM的SHA是什么？固定快照的 VM testdata 和 instrumented 两族不同，本地toolkit七个WASM与instrumented相同；哪族用于目标表？compute工作量／编译器／Gas插桩具体版本是什么？不通过改Guest或调循环去拟合数字。
6. 当时开启Reuse的精确diff是什么？literal true何时加入？是否仍以errCount>10作为丢弃阈值？Trap／panic的实例在Revert前如何标记和处理？
7. 当时的 Store共享、WASI freelist、Pool容量／grow／refresh及Native库是否与c3相同？是否存在没提交的本地补丁？
8. 原签名者与身份初始化、ERC721账户／授权／token输入、fact key、raffle人员数、itinerary历史长度是什么？如何重置账本、避免重复写入失败？
9. identity.isApprovedUser 在表中是 query 还是提交 invoke？如果是 query，应核对的是VM／查询性能，不能同时称为成功上链提交TPS。
10. 有无Reuse与Fresh的Gas／业务收据、失败／慢交易、后台关闭栈及资源数据？原Pool关闭是否观察到Revert goroutine卡addInstanceC？

当前已找到的是本地候选配置／脚本与部分旧日志，未确认这些正是表中12行的原件。不能把“文件存在”当作“历史协议已恢复”。
