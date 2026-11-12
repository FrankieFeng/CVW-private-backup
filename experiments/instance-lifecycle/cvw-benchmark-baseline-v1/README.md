# CVW 37-method Original Pool baseline V1

## 表A：VM Invoke

| 方法 | Reuse TPS | Fresh TPS | Reuse P50 ms | Fresh P50 ms | Gas一致 | Reuse真实性 | Fresh真实性 | 退出状态 |
|---|---:|---:|---:|---:|---|---|---|---|
| bigInput.inputSize | 12532.2 | 259.9 | 0.061 | 3.626 | True | PASS | PASS | async close未等待 |
| bigInput.inputSizeMulti | 13202.4 | 293.6 | 0.063 | 3.166 | True | PASS | PASS | async close未等待 |
| bigInput.ioHeavy | N/A | N/A | N/A | N/A | N/A | N/A | N/A | INVALID_BUSINESS_RESULT: expected 100; observed empty result and gas=0 |
| compute.bigNumCal | 4657.1 | 279.1 | 0.198 | 3.297 | True | PASS | PASS | async close未等待 |
| compute.hashCal | 6470.2 | 296.4 | 0.138 | 3.170 | True | PASS | PASS | async close未等待 |
| compute.normalCal | 13.0 | 13.0 | 76.705 | 77.108 | True | PASS | PASS | async close未等待 |
| erc721.accountTokens | N/A | N/A | N/A | N/A | N/A | N/A | N/A | UNSUPPORTED_BY_CURRENT_TESTINVOKE: Code=1 after legal mint setup |
| erc721.approve | N/A | N/A | N/A | N/A | N/A | N/A | N/A | UNSUPPORTED_BY_CURRENT_TESTINVOKE: empty synthetic sender cannot authorize approve |
| erc721.balanceOf | 8665.4 | 287.7 | 0.092 | 3.229 | True | PASS | PASS | async close未等待 |
| erc721.getApproved | 9745.3 | 288.2 | 0.086 | 3.250 | True | PASS | PASS | async close未等待 |
| erc721.mint | 3572.8 | 289.5 | 0.229 | 3.260 | False | PASS | PASS | async close未等待 |
| erc721.mint2 | 8632.4 | 267.1 | 0.090 | 3.615 | False | PASS | PASS | async close未等待 |
| erc721.name | 9168.6 | 271.3 | 0.087 | 3.429 | True | PASS | PASS | async close未等待 |
| erc721.ownerOf | 8574.5 | 288.1 | 0.091 | 3.244 | True | PASS | PASS | async close未等待 |
| erc721.setApprovalForAll2 | 7274.0 | 269.1 | 0.115 | 3.479 | True | PASS | PASS | async close未等待 |
| erc721.symbol | 8065.4 | 252.6 | 0.095 | 3.788 | True | PASS | PASS | async close未等待 |
| erc721.tokenLatestTxInfo | 8913.9 | 272.8 | 0.097 | 3.381 | True | PASS | PASS | async close未等待 |
| erc721.tokenMetadata | 8169.9 | 292.0 | 0.097 | 3.206 | True | PASS | PASS | async close未等待 |
| erc721.tokenURI | 9454.0 | 278.7 | 0.089 | 3.314 | True | PASS | PASS | async close未等待 |
| erc721.transferFrom | 2433.6 | 224.0 | 0.368 | 4.283 | False | PASS | PASS | async close未等待 |
| exchange.buyNow | N/A | N/A | N/A | N/A | N/A | N/A | N/A | VM_INVOKE_CROSS_CONTRACT_INCOMPLETE |
| fact.findByFileHash | 5751.8 | 264.5 | 0.137 | 3.551 | True | PASS | PASS | async close未等待 |
| fact.save | 6182.9 | 296.6 | 0.137 | 3.171 | True | PASS | PASS | async close未等待 |
| fact.saveAndFindByFileHash | 5292.5 | 285.0 | 0.155 | 3.277 | False | PASS | PASS | async close未等待 |
| identity.addWriteList | 6965.4 | 296.6 | 0.075 | 3.169 | True | PASS | PASS | async close未等待 |
| identity.address | N/A | N/A | N/A | N/A | N/A | N/A | N/A | UNSUPPORTED_BY_CURRENT_TESTINVOKE: empty synthetic sender |
| identity.alterAdminAddress | N/A | N/A | N/A | N/A | N/A | N/A | N/A | UNSUPPORTED_BY_CURRENT_TESTINVOKE: empty synthetic sender/admin |
| identity.callerAddress | N/A | N/A | N/A | N/A | N/A | N/A | N/A | VM_INVOKE_CROSS_CONTRACT_INCOMPLETE |
| identity.isApprovedUser | 10952.5 | 247.4 | 0.081 | 3.910 | True | PASS | PASS | async close未等待 |
| identity.removeWriteList | 13649.8 | 238.5 | 0.060 | 4.111 | True | PASS | PASS | async close未等待 |
| itinerary.queryHistory | N/A | N/A | N/A | N/A | N/A | N/A | N/A | UNSUPPORTED_BY_CURRENT_TESTINVOKE: Guest returns Code=1 |
| itinerary.save | 5658.4 | 310.4 | 0.138 | 3.011 | False | PASS | PASS | async close未等待 |
| itinerary.saveAndQueryHistory | N/A | N/A | N/A | N/A | N/A | N/A | N/A | UNSUPPORTED_BY_CURRENT_TESTINVOKE: Guest returns Code=1 |
| raffle.query | 9699.8 | 273.9 | 0.088 | 3.306 | True | PASS | PASS | async close未等待 |
| raffle.raffle | N/A | N/A | N/A | N/A | N/A | N/A | N/A | INVALID_BUSINESS_RESULT: 97/100 empty results despite ContractResult.Code=0 |
| raffle.registRaffle | 4156.8 | 297.8 | 0.195 | 3.192 | False | PASS | PASS | async close未等待 |
| raffle.registerAll | 5846.5 | 282.1 | 0.128 | 3.341 | False | PASS | PASS | async close未等待 |

TPS严格为 `successCnt / sum(InvokeTime executionTime)`。29个方法完成每模式3个独立进程、每进程100次；其中27个形成主TPS，`bigInput.ioHeavy` 与 `raffle.raffle` 因业务结果不正确降级为N/A。另有8个方法在预检阶段即无法由当前TestInvoke构造可信业务状态。BASE-R日志存在相同Instance UUID反复Get/Revert；BASE-F所有正式运行均为reuse_return=0且执行后进入discard分支。

`fact.findByFileHash` 与 `compute.normalCal` 的 Fresh batch1 各发生一次宿主时钟回拨，产生负executionTime；原样保留并新增batch4。Reuse主汇总使用原batch1/2/3，Fresh使用batch2/3/4。`normalCal` Reuse batch4又观测到一次回拨，作为异常证据保留但不进入主表。

## 表B：4-node VM-log

| 方法 | Reuse VM-log TPS | Fresh VM-log TPS | 相对差异 | 成功发送数 | VM日志数 | Gas/业务状态 | 节点退出状态 |
|---|---:|---:|---:|---:|---:|---|---|
| bigInput.inputSize | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| bigInput.inputSizeMulti | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| bigInput.ioHeavy | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| compute.bigNumCal | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| compute.hashCal | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| compute.normalCal | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.accountTokens | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.approve | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.balanceOf | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.getApproved | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.mint | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.mint2 | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.name | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.ownerOf | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.setApprovalForAll2 | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.symbol | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.tokenLatestTxInfo | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.tokenMetadata | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.tokenURI | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| erc721.transferFrom | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| exchange.buyNow | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| fact.findByFileHash | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| fact.save | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| fact.saveAndFindByFileHash | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| identity.addWriteList | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| identity.address | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| identity.alterAdminAddress | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| identity.callerAddress | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| identity.isApprovedUser | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| identity.removeWriteList | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| itinerary.queryHistory | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| itinerary.save | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| itinerary.saveAndQueryHistory | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| raffle.query | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| raffle.raffle | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| raffle.registRaffle | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |
| raffle.registerAll | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |

## 王浅秋12方法sanity check

| 方法 | 参考TPS | BASE-R VM Invoke TPS | 差异 | ±10%内 |
|---|---:|---:|---:|---|
| compute.bigNumCal | 295.8 | 4657.088 | 1474.40% | False |
| compute.hashCal | 769.6 | 6470.212 | 740.72% | False |
| compute.normalCal | 408.7 | 12.997 | -96.82% | False |
| erc721.mint | 4077.5 | 3572.761 | -12.38% | False |
| erc721.setApprovalForAll2 | 1590.1 | 7273.976 | 357.45% | False |
| erc721.transferFrom | 1590.8 | 2433.650 | 52.98% | False |
| exchange.buyNow | 881.2 | N/A | N/A | N/A |
| fact.saveAndFindByFileHash | 2959.1 | 5292.508 | 78.86% | False |
| identity.addWriteList | 1346.1 | 6965.367 | 417.45% | False |
| identity.isApprovedUser | 1410.3 | 10952.543 | 676.61% | False |
| raffle.registRaffle | 3069.1 | 4156.826 | 35.44% | False |
| itinerary.saveAndQueryHistory | 2077.0 | N/A | N/A | N/A |

四节点阶段未运行。工作区缺少指定的 `压测操作说明(1).md`；现有 `chainmaker-go` 工作区含用户未提交修改，并且 go.mod 指向主 `CVW` 而非本基线worktree；现有 `const_config.yml` 还是loop_num=10。为避免覆盖用户修改、运行错误源码身份或擅自编造协议，本轮没有启动/重置集群。

## 主要观察

- `normalCal` 是Guest计算主导场景，Reuse/Fresh接近；许多短方法的Reuse远快于Forced Fresh。
- 多个写方法在Reuse与Fresh之间出现Gas不一致，详见 `CORRECTNESS.csv`。这是真实观察，不被改写或删除。
- BASE-F进程都退出且PID消失，但原 `vmPool.close()` 只发送close信号、不等待refresh loop排空。正式运行不能证明池已正常排空，Fresh若干样本在close前还出现`current_size != inventory`。
- `buyNow` 在VM TestInvoke层为 `VM_INVOKE_CROSS_CONTRACT_INCOMPLETE`，没有用Factory Harness数字替代。
- 王浅秋12方法值仅作sanity check；由于10个方法N/A、Guest身份差异见manifest且四节点未运行，本结果不能宣称完整复现历史表。
