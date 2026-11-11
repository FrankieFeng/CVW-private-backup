# 正确性与停止状态

**本轮 NOT_TESTED：三个预检方法及12个正式方法全部0次。** 下面是预检验收要求，不是执行记录。POOL_TRACE.csv 和 RESOURCE_SUMMARY.csv 只有表头；不得以本文件代替收据。

## 逐笔证据

每笔保存原始 Gas、ContractResult.Code/Result/Message、完整 RWSet、事件顺序与参数、前后账本摘要及必要业务键值。直接 VM 内存账本若未来使用，必须明确没有真实上链，不能填 CMC 提交数。成功不仅是顶层返回码0，还须验证预期业务状态；失败／慢交易也完整保留。

Gas 的参照应来自冻结输入、ctx参数及同一构件的已验证结果；首次与复用命中都需要逐笔记录。新旧 TxID／ctx_ptr 的序列化长度可能影响 Gas，不得关闭检查或将漂移样本删掉。Reuse 与 Fresh 如未来比较，应有相同初态、逻辑位置与验证规则。

## buyNow 的六个真实子调用

冻结 exchange.go:48/57/65/77/88/101 顺序：

1. identity.addWriteList(from,to)：实际写入并返回 add write list success。
2. identity.isApprovedUser(from)：读取上一子调用效果，返回 true。
3. identity.isApprovedUser(to)：返回 true。
4. erc721.mint(from,tokenId,metadata)：唯一 token，实际创建资产，返回 mint success。
5. erc721.setApprovalForAll2(approvalFrom=from)：调用者与 approvalFrom 不同，实际授权与事件。
6. erc721.transferFrom(from,to,tokenId)：真实转移，返回 transfer success。

记录每层深度、Instance UUID、Gas、RWSet 和事件，根成功后核验 ownerOf(tokenId)=to、from/to 余额变化、授权与元数据、identity状态以及根 buyNow 事件。不能只证明顶层调用到一个模拟 Host；静态读到六个调用不等于本轮动态走过六次。

## 其他写操作

mint／buyNow 使用不碰撞的 token 命名空间；transferFrom 的 token 必须由匹配 owner 实际持有，转完不能再次从旧 owner 转；setApprovalForAll2 不能令调用者等于 approvalFrom。fact 唯一 file_hash 后查询记录字段；identity.addWriteList 后读回身份；isApprovedUser 先确立允许状态且明确 query/invoke；raffle 使用非空合法人员列表及确定时间戳／level；itinerary 每笔合法 phone 和可解析 JSON，确认对应历史记录。

方法初态与输入细目见 INPUT_REQUIREMENTS.csv；未冻结实际签名者、业务地址、TxID和 payload，不能声称初态可复现或业务通过。

## 当前停止原因

- 历史表与某一压测配置、统计入口和 WASM 家族尚未绑定。
- 原错误计数阈值、panic defer 顺序和 CallMethod err 重写不能支持简单 Reuse 开关的错误隔离保证。
- 原关闭／后台排空未获本轮验证；既有 Forced Fresh 失败样本保留不动。

本轮没有发生新 Trap、native 崩溃、资源超限或动态死锁；这些是启动前发现的问题与历史证据。不能把 NOT_RUN 写成预检 FAIL，也不能把源码风险写成已复现故障。
