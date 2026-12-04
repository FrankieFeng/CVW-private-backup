# 正确性与证据边界

正式2664根全部status=0/code=0。R0/F3各888笔逐位置与F0相同TxID、初始账本、最终账本摘要、完整Result/Gas/事件及RWSet匹配。RWSet的读写数组按完整JSON排序比较，避免map遍历顺序误判；事件顺序不排序。所有实际原始值保留在STEP47 JSON，不仅保留相等标志。

R0首次111笔、重复777笔均匹配；37方法没有观察到仅Gas不同或业务不同类别。SHA三次(R0/F0)/一次(F3)与Runtime Clone保留由costs记录核对。F3的Arena Guest属于同源布局构建，未混入B1、PB裁剪或128页方案。

buyNow每组24根，每根6子，三个组共432次真实子调用；callerAddress共72次真实子调用。子调用Actual NewInstance>0、reuse_hit=false，实际逻辑ID与Root不同且不重复，Gas/顺序/code逐笔匹配F0。原始根与子累计Gas不相加。

每个R0系列根ID不变且7次hit；111对系列的F0 Instance/Store创建数均比R0多7，析构数同样配平。Root在Owner内系列末Close；333正式进程Exit0，managed_pending0，Store3255/3255、Instance2904/2904。1536MiB/220线程/32Owner预算未触发。

WASI专用数量没有新增计数；依赖既有managed对象登记与LIFO析构、总pending=0及进程退出，不能冒称新增了独立WASI计数验证。无强制GC或业务Sleep；外部资源observer每25ms轮询不控制业务节奏。

not_tested：变化的sender/输入/合约升级与长序列Guest残留、异常/Trap主动注入、Memory/Globals/Tables逐字节状态、持有Root的并发Reset/Stop、并发/节点E2E。外部账本每次恢复初态，不证明持续累计交易流等价。实际没有失败/Trap/Guard，因此没有失败样本可供回滚结论；没有删除或过滤任何正式调用。
