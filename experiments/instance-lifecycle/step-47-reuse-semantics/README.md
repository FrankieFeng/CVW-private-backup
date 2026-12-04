# Step-47：37方法受控根Reuse性能与语义画像

完成8合约37方法×R0/F0/F3×3批×8根 = **2664笔正式根调用**，三组/每方法各24笔；其中首次3笔、后续复用位置21笔。正式根/子Instance Invoke共3168次（buyNow每根6子，callerAddress每根1子）。R0复用命中777次，111个根系列各自连续使用一个Instance8次。所有正式业务成功、零Native守卫/超时/资源配平失败。

**R0是安全Owner内的受控根Reuse适配器，不是官方Pool。** 单Owner固定OS线程，根Instance/Store/WASI保留，子调用每次Fresh；每次调用重建SimContext并重新设置Gas，Guest状态不清空。F0/F3从Step45B冻结实现补采本轮新对照，采用相同实验scope；历史45B仅另列`HISTORICAL_45B_REFERENCE.csv`，未改动或混入配对。新scope及目标不额外预热带来口径差异，不能将本轮绝对值冒充历史45B原始统计。

## 结论

- 相对F0：37方法的三个批次配对节省中位数均为正。相对F3：探索性批次bootstrap区间支持R0更快5方法、支持F3更快8方法、跨零24方法。仅三批，不是生产安全认证或普遍统计定论；区间针对三个批次的配对中位数，不是把21次当21个独立实验。
- R0更快于F3的候选：bigInput_inputSizeMulti, compute_bigNumCal, erc721_ownerOf, itinerary_save, raffle_query。其中包含写状态方法，性能候选不等于可无条件复用。
- F3更快的候选：bigInput_inputSize, erc721_name, erc721_symbol, exchange_buyNow, fact_findByFileHash, fact_save, fact_saveAndFindByFileHash, identity_callerAddress。buyNow尤其明显：R0约86.080ms、F3约46.725ms；根复用并未省去六次Fresh子调用的成本。R0/F0仍有Clone+三次SHA，F3为Clone+一次输入SHA，A/Copy亦覆盖子调用；该差异不能全归因于Reuse。
- normalCal约85.419ms(R0)/92.708ms(F0)/85.464ms(F3)，相对F3不确定；Guest执行主导时，跳过初始化的相对收益较小。不要只看P50相近就声称两个实现等效。
- 37方法在本轮固定输入、每位置等价外部初态下，Gas、返回值、RWSet、事件、最终账本均匹配F0；子调用顺序、Gas、成功状态亦匹配。没有观察到可据此列入“Gas/状态差异回退名单”的方法，**不代表不存在Guest状态残留，也不证明任意输入/长序列复用隔离**。

## 表A：完整性能对照

单位为RunContract重复位置P50 ms / 实际重复根Calls/s。后者=三批成功根数21÷三批重复窗口秒数之和，包含fixture状态准备/结果收集及最终Root同步Close，不能用1/P50替代。每组位置0首次调用未丢弃，另列`PERFORMANCE.csv`的`*_first_p50_ms`及`POSITION_PROFILE.csv`。Module编译/init/setup在cold窗口，Manager Stop/Module最终关闭在系列后单列为正常退出，不计热态吞吐。不是SDK E2E或节点TPS。

| 方法 | R0 ms / Calls/s | F0 ms / Calls/s | F3 ms / Calls/s |
|---|---:|---:|---:|
| bigInput.inputSize | 6.542 / 115.4 | 11.726 / 69.4 | 6.238 / 127.4 |
| bigInput.inputSizeMulti | 5.846 / 120.4 | 12.222 / 66.6 | 7.697 / 103.0 |
| bigInput.ioHeavy | 11.215 / 72.0 | 17.506 / 51.8 | 11.276 / 76.8 |
| compute.bigNumCal | 19.460 / 47.0 | 27.516 / 34.8 | 21.173 / 43.2 |
| compute.hashCal | 9.433 / 91.6 | 15.655 / 58.3 | 9.604 / 87.9 |
| compute.normalCal | 85.419 / 11.2 | 92.708 / 10.6 | 85.464 / 11.4 |
| erc721.accountTokens | 6.542 / 114.9 | 10.965 / 80.8 | 6.226 / 130.2 |
| erc721.approve | 5.904 / 133.6 | 10.827 / 81.7 | 6.138 / 120.4 |
| erc721.balanceOf | 6.351 / 123.5 | 11.033 / 79.9 | 6.017 / 130.2 |
| erc721.getApproved | 5.728 / 136.4 | 11.458 / 76.0 | 5.810 / 142.1 |
| erc721.mint | 6.637 / 117.6 | 11.954 / 73.0 | 6.431 / 122.6 |
| erc721.mint2 | 6.926 / 114.9 | 11.131 / 79.1 | 7.084 / 112.7 |
| erc721.name | 6.632 / 111.2 | 11.645 / 71.9 | 5.901 / 134.7 |
| erc721.ownerOf | 5.745 / 135.2 | 10.688 / 80.1 | 6.406 / 119.6 |
| erc721.setApprovalForAll2 | 7.604 / 111.0 | 11.639 / 74.2 | 6.314 / 126.1 |
| erc721.symbol | 6.384 / 119.4 | 11.010 / 78.3 | 6.108 / 123.1 |
| erc721.tokenLatestTxInfo | 5.780 / 126.0 | 11.416 / 72.9 | 6.360 / 128.2 |
| erc721.tokenMetadata | 5.648 / 135.3 | 10.585 / 79.4 | 5.875 / 139.9 |
| erc721.tokenURI | 6.110 / 126.4 | 11.286 / 73.5 | 6.344 / 133.1 |
| erc721.transferFrom | 6.316 / 120.1 | 11.716 / 76.7 | 6.707 / 123.7 |
| exchange.buyNow | 86.080 / 11.1 | 100.334 / 9.8 | 46.725 / 20.2 |
| fact.findByFileHash | 6.518 / 118.0 | 10.185 / 82.6 | 6.185 / 133.3 |
| fact.save | 6.737 / 118.5 | 11.449 / 77.6 | 6.196 / 128.4 |
| fact.saveAndFindByFileHash | 6.716 / 111.6 | 13.057 / 72.0 | 5.927 / 127.2 |
| identity.addWriteList | 5.791 / 130.5 | 11.508 / 77.0 | 5.764 / 135.7 |
| identity.address | 6.361 / 125.5 | 10.921 / 79.6 | 5.949 / 125.9 |
| identity.alterAdminAddress | 6.550 / 120.9 | 12.690 / 68.6 | 6.428 / 117.5 |
| identity.callerAddress | 17.007 / 52.8 | 23.423 / 39.5 | 14.133 / 66.9 |
| identity.isApprovedUser | 5.515 / 140.1 | 11.041 / 79.2 | 5.805 / 139.2 |
| identity.removeWriteList | 5.416 / 140.6 | 10.451 / 80.9 | 5.475 / 153.8 |
| itinerary.queryHistory | 6.314 / 128.2 | 12.248 / 74.3 | 6.512 / 128.2 |
| itinerary.save | 6.180 / 127.1 | 11.073 / 78.4 | 6.931 / 112.2 |
| itinerary.saveAndQueryHistory | 6.717 / 122.7 | 12.560 / 68.8 | 6.685 / 123.9 |
| raffle.query | 5.844 / 124.2 | 10.831 / 77.6 | 6.204 / 130.4 |
| raffle.raffle | 6.013 / 122.2 | 11.205 / 79.8 | 6.578 / 126.2 |
| raffle.registRaffle | 6.791 / 112.6 | 12.300 / 71.1 | 6.439 / 117.9 |
| raffle.registerAll | 7.042 / 113.1 | 12.509 / 69.6 | 6.326 / 124.0 |

## 表B：语义分类

每位置预期为同批同位置F0真实结果，加历史业务夹具断言；不是对所有方法都具备独立形式化业务规范。初始账本/历史每次恢复为setup快照，Guest状态保留；本轮评估的是等价外部初态的重复请求，不是持续累计账本的生产交易流。Gas为当前Wasmer6.0.1/Guest/Host组合实测值，不能与旧native版本百万级计费基线混比。首次调用3/3亦匹配。

| 方法 | F0/R0重复Gas | 返回值 / RWSet / 事件 / 最终账本 | 重复匹配数 | 分类 |
|---|---:|---|---:|---|
| bigInput.inputSize | 24 | 均一致 | 21/21 | 固定夹具匹配 |
| bigInput.inputSizeMulti | 146 | 均一致 | 21/21 | 固定夹具匹配 |
| bigInput.ioHeavy | 6041 | 均一致 | 21/21 | 固定夹具匹配 |
| compute.bigNumCal | 120027 | 均一致 | 21/21 | 固定夹具匹配 |
| compute.hashCal | 120019 | 均一致 | 21/21 | 固定夹具匹配 |
| compute.normalCal | 100000019 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.accountTokens | 109 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.approve | 76 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.balanceOf | 37 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.getApproved | 26 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.mint | 235 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.mint2 | 97 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.name | 13 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.ownerOf | 26 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.setApprovalForAll2 | 36 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.symbol | 13 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.tokenLatestTxInfo | 39 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.tokenMetadata | 39 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.tokenURI | 30 | 均一致 | 21/21 | 固定夹具匹配 |
| erc721.transferFrom | 298 | 均一致 | 21/21 | 固定夹具匹配 |
| exchange.buyNow | 12612158 | 均一致 | 21/21 | 固定夹具匹配 |
| fact.findByFileHash | 90 | 均一致 | 21/21 | 固定夹具匹配 |
| fact.save | 107 | 均一致 | 21/21 | 固定夹具匹配 |
| fact.saveAndFindByFileHash | 154 | 均一致 | 21/21 | 固定夹具匹配 |
| identity.addWriteList | 35 | 均一致 | 21/21 | 固定夹具匹配 |
| identity.address | 11 | 均一致 | 21/21 | 固定夹具匹配 |
| identity.alterAdminAddress | 81 | 均一致 | 21/21 | 固定夹具匹配 |
| identity.callerAddress | 200045 | 均一致 | 21/21 | 固定夹具匹配 |
| identity.isApprovedUser | 40 | 均一致 | 21/21 | 固定夹具匹配 |
| identity.removeWriteList | 35 | 均一致 | 21/21 | 固定夹具匹配 |
| itinerary.queryHistory | 384 | 均一致 | 21/21 | 固定夹具匹配 |
| itinerary.save | 127 | 均一致 | 21/21 | 固定夹具匹配 |
| itinerary.saveAndQueryHistory | 251 | 均一致 | 21/21 | 固定夹具匹配 |
| raffle.query | 13 | 均一致 | 21/21 | 固定夹具匹配 |
| raffle.raffle | 244 | 均一致 | 21/21 | 固定夹具匹配 |
| raffle.registRaffle | 309 | 均一致 | 21/21 | 固定夹具匹配 |
| raffle.registerAll | 70 | 均一致 | 21/21 | 固定夹具匹配 |

## 资源与边界

333个正式进程均正常退出；Store **3255/3255**、Instance **2904/2904** 创建/关闭配平，managed_pending全部0。峰值RSS 547.781MiB，线程41；最大Owner accepted=12（原预算32）。Artifact8项/64MiB、1536MiB/220线程守卫不变。WASI沿managed scope同步析构，未单独新增WASI专用计数，不能将Store计数冒称WASI计数。

111个匹配系列中F0相对R0均恰好多创建/关闭7个Store及Instance（`audit/ROOT_REUSE_COUNTER_PROOF.csv`），与R0每系列7次命中及子Fresh日志互相印证。序列结束在Owner内显式关闭Root；持有Root的Reset/在途Stop并发路径未在本轮动态覆盖（单Worker顺序执行），不据此宣称所有生命周期场景通过。

实验预检：reuse1五方法R0共15笔；修正**仅测试事件读取次序**后冻结reuse2，六方法三组共54笔最小预检。预检不进正式统计，旧原始日志保留。旧预检reuse1二进制SHA `5f2ba90c57e05677204f5c87e2f9f675aa3b356e5df33b7eed69131dc298917a`；正式/三组预检reuse2 SHA `7b6dd11a4fbf7cea2a2bb100d1f05c57e9736ce6eb23b48a870eccc64ccf473f`。每个command.json记录实际binary_sha，二者不混用。

## 策略建议

优先把“收益明显且业务结果可验证”的小型调用作为进一步Reuse隔离研究候选。复杂跨合约buyNow/callerAddress优先保留F3；normalCal等Guest主导场景不宜为小额不确定增益承担复杂复用治理。写操作、授权/身份、版本变更、异常/Trap和未知输入仍需先做长序列、多输入状态验证；本轮无差异并不免除回退要求。R0尚未叠加SHA优化，不能据本轮判断所有潜在Reuse组合的上限。

本轮已结束；不扩展并发，不执行节点E2E，不开发Renew/Pool，不push。

## 证据与复算

- `SAMPLES.csv`逐调用位置、RunContract/Factory/Owner/Gas/各项相等性；原始结果与RWSet在raw_logs的STEP47 JSON，含TxID和账本摘要。
- `CALL_TRACE.csv`根/子实际ID、Store、reuse_hit/index、NewInstance/_start等；invoke_begin中的ID是分配尝试号，实际持有Instance ID以invoke_end为准。
- `PERFORMANCE.csv`含首次/重复P50/P95、全系列及重复窗口Calls/s；`WINDOWS.csv`含实际分母、冷准备、最终Close、CPU；`BATCHES.csv`三批独立结果。
- `PAIRED_EFFECTS.csv`同批同位置差值，正值代表右侧更快；CI以3个批次配对中位数bootstrap（枚举27次有放回组合，线性分位数），探索性；不是独立Median相减。
- `SEMANTICS.csv`分类，`POSITION_PROFILE.csv`复用次数/位置与Gas/耗时关系；`RESOURCE_SUMMARY.csv`全部正式及预检资源。
- 每进程命令、输出、native加载maps、退出与资源结果均在`raw_logs/`。构建源码hash/native身份在`audit/`，Guest身份在`inputs/*-manifest.json`。

```bash
cd /home/frankie/mygitprojects/.worktrees/cvw-step47/experiments/instance-lifecycle/step-47-reuse-semantics
python3 scripts/verify_source.py
python3 scripts/analyze47.py
python3 scripts/report47.py
```

以上仅复算已有文件、不重新执行性能测试。`scripts/collect.py formal 8`为原采集入口，已有outcome自动跳过，失败记录保留且禁止盲目重试。
