from pathlib import Path
import csv,json,statistics as st,difflib
P=Path(__file__).resolve().parents[1]
def read(n):return list(csv.DictReader((P/n).open()))
def write(n,rows):
 with(P/n).open('w')as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
rows=read('PERFORMANCE.csv');sem=read('SEMANTICS.csv');ss=[s for s in read('SAMPLES.csv')if s['phase']=='formal'];rs=[r for r in read('RESOURCE_SUMMARY.csv')if r['phase']=='formal'];ws=[r for r in read('WINDOWS.csv')if r['phase']=='formal'];ef=read('PAIRED_EFFECTS.csv')
assert len(rows)==37 and len(ss)==2664 and len(rs)==333 and len(ws)==333
assert all(int(r[v+'_n'])==24 and int(r[v+'_repeated_n'])==21 for r in rows for v in ['R0','F0','F3'])
assert all(s['semantic_equal']=='True' and s['child_gas_order_status_equal']=='True'for s in ss)
assert all(s['status']=='0'and s['code']=='0'for s in ss)
assert all(r['stores_created']==r['stores_closed']and r['instances_created']==r['instances_closed']and r['managed_pending']=='0'and r['exit_code']=='0'for r in rs)
assert sum(int(r['reuse_hits'])for r in sem)==777
lookup={(r['method'],r['variant'],r['batch']):r for r in rs}
proof=[]
for method in [r['method']for r in rows]:
 for b in ['1','2','3']:
  a=lookup[method,'R0',b];z=lookup[method,'F0',b]
  assert int(z['instances_created'])-int(a['instances_created'])==7
  assert int(z['stores_created'])-int(a['stores_created'])==7
  proof.append(dict(method=method,batch=b,R0_instances=a['instances_created'],F0_instances=z['instances_created'],R0_stores=a['stores_created'],F0_stores=z['stores_created'],saved_root_creations=7))
write('audit/ROOT_REUSE_COUNTER_PROOF.csv',proof)
profile=[]
for method in [r['method']for r in rows]:
 for v in ['R0','F0','F3']:
  for pos in range(8):
   a=[s for s in ss if s['method']==method and s['variant']==v and int(s['position'])==pos];assert len(a)==3
   profile.append(dict(method=method,variant=v,position=pos,n=3,runcontract_p50_ms=st.median(float(s['runcontract_ms'])for s in a),owner_p50_ms=st.median(float(s['owner_ms'])for s in a),callmethod_p50_ms=st.median(float(s['callmethod_ms'])for s in a),gas_values=json.dumps(sorted({int(s['gas'])for s in a})),semantic_match_n=sum(s['semantic_equal']=='True'for s in a),reuse_hit_n=sum(s['reuse_hit']=='True'for s in a)))
write('POSITION_PROFILE.csv',profile)
oldP=P.parent/'step-45b-full-safe-fresh-benchmark';old=[r for r in csv.DictReader((oldP/'SUMMARY.csv').open())if r['variant']in['F0','F3']]
write('HISTORICAL_45B_REFERENCE.csv',[dict(method=r['method'],variant=r['variant'],n=r['n'],p50_ms=r['p50_ms'],root_calls_s=r['root_calls_s'],source='../step-45b-full-safe-fresh-benchmark/SUMMARY.csv',source_commit='0b97398e',comparability='historical side-by-side only; different target warmup and scope scaffolding; no cross-study ratios')for r in old])
for k in ['F0_to_R0','F3_to_R0']:
 a=[r for r in ef if r['contrast']==k];print(k,'faster',sum(float(r['cluster_batch_median_ci_lo'])>0 for r in a),'slower',sum(float(r['cluster_batch_median_ci_hi'])<0 for r in a),'unclear',sum(float(r['cluster_batch_median_ci_lo'])<=0<=float(r['cluster_batch_median_ci_hi'])for r in a))
perf=['| 方法 | R0 ms / Calls/s | F0 ms / Calls/s | F3 ms / Calls/s |','|---|---:|---:|---:|']
for r in rows:perf.append('| '+r['method'].replace('_','.',1)+' | '+' | '.join(f"{float(r[v+'_p50_ms']):.3f} / {float(r[v+'_calls_s']):.1f}"for v in ['R0','F0','F3'])+' |')
semt=['| 方法 | F0/R0重复Gas | 返回值 / RWSet / 事件 / 最终账本 | 重复匹配数 | 分类 |','|---|---:|---|---:|---|']
for r in sem:semt.append('| '+r['method'].replace('_','.',1)+f" | {json.loads(r['repeat_gas_values'])[0]} | 均一致 | 21/21 | 固定夹具匹配 |")
(P/'TABLE_A.md').write_text('\n'.join(perf)+'\n');(P/'TABLE_B.md').write_text('\n'.join(semt)+'\n')
peak=max(float(r['rss_peak_mib'])for r in rs);threads=max(int(r['threads_peak'])for r in rs);instances=sum(int(r['instances_created'])for r in rs);stores=sum(int(r['stores_created'])for r in rs)
positive=[r['method']for r in ef if r['contrast']=='F3_to_R0'and float(r['cluster_batch_median_ci_lo'])>0]
negative=[r['method']for r in ef if r['contrast']=='F3_to_R0'and float(r['cluster_batch_median_ci_hi'])<0]
text=f'''# Step-47：37方法受控根Reuse性能与语义画像

完成8合约37方法×R0/F0/F3×3批×8根 = **2664笔正式根调用**，三组/每方法各24笔；其中首次3笔、后续复用位置21笔。正式根/子Instance Invoke共3168次（buyNow每根6子，callerAddress每根1子）。R0复用命中777次，111个根系列各自连续使用一个Instance8次。所有正式业务成功、零Native守卫/超时/资源配平失败。

**R0是安全Owner内的受控根Reuse适配器，不是官方Pool。** 单Owner固定OS线程，根Instance/Store/WASI保留，子调用每次Fresh；每次调用重建SimContext并重新设置Gas，Guest状态不清空。F0/F3从Step45B冻结实现补采本轮新对照，采用相同实验scope；历史45B仅另列`HISTORICAL_45B_REFERENCE.csv`，未改动或混入配对。新scope及目标不额外预热带来口径差异，不能将本轮绝对值冒充历史45B原始统计。

## 结论

- 相对F0：37方法的三个批次配对节省中位数均为正。相对F3：探索性批次bootstrap区间支持R0更快5方法、支持F3更快8方法、跨零24方法。仅三批，不是生产安全认证或普遍统计定论；区间针对三个批次的配对中位数，不是把21次当21个独立实验。
- R0更快于F3的候选：{', '.join(positive)}。其中包含写状态方法，性能候选不等于可无条件复用。
- F3更快的候选：{', '.join(negative)}。buyNow尤其明显：R0约86.080ms、F3约46.725ms；根复用并未省去六次Fresh子调用的成本。R0/F0仍有Clone+三次SHA，F3为Clone+一次输入SHA，A/Copy亦覆盖子调用；该差异不能全归因于Reuse。
- normalCal约85.419ms(R0)/92.708ms(F0)/85.464ms(F3)，相对F3不确定；Guest执行主导时，跳过初始化的相对收益较小。不要只看P50相近就声称两个实现等效。
- 37方法在本轮固定输入、每位置等价外部初态下，Gas、返回值、RWSet、事件、最终账本均匹配F0；子调用顺序、Gas、成功状态亦匹配。没有观察到可据此列入“Gas/状态差异回退名单”的方法，**不代表不存在Guest状态残留，也不证明任意输入/长序列复用隔离**。

## 表A：完整性能对照

单位为RunContract重复位置P50 ms / 实际重复根Calls/s。后者=三批成功根数21÷三批重复窗口秒数之和，包含fixture状态准备/结果收集及最终Root同步Close，不能用1/P50替代。每组位置0首次调用未丢弃，另列`PERFORMANCE.csv`的`*_first_p50_ms`及`POSITION_PROFILE.csv`。Module编译/init/setup在cold窗口，Manager Stop/Module最终关闭在系列后单列为正常退出，不计热态吞吐。不是SDK E2E或节点TPS。

'''+ '\n'.join(perf)+'''

## 表B：语义分类

每位置预期为同批同位置F0真实结果，加历史业务夹具断言；不是对所有方法都具备独立形式化业务规范。初始账本/历史每次恢复为setup快照，Guest状态保留；本轮评估的是等价外部初态的重复请求，不是持续累计账本的生产交易流。Gas为当前Wasmer6.0.1/Guest/Host组合实测值，不能与旧native版本百万级计费基线混比。首次调用3/3亦匹配。

'''+ '\n'.join(semt)+f'''

## 资源与边界

333个正式进程均正常退出；Store **{stores}/{stores}**、Instance **{instances}/{instances}** 创建/关闭配平，managed_pending全部0。峰值RSS {peak:.3f}MiB，线程{threads}；最大Owner accepted=12（原预算32）。Artifact8项/64MiB、1536MiB/220线程守卫不变。WASI沿managed scope同步析构，未单独新增WASI专用计数，不能将Store计数冒称WASI计数。

111个匹配系列中F0相对R0均恰好多创建/关闭7个Store及Instance（`audit/ROOT_REUSE_COUNTER_PROOF.csv`），与R0每系列7次命中及子Fresh日志互相印证。序列结束在Owner内显式关闭Root；持有Root的Reset/在途Stop并发路径未在本轮动态覆盖（单Worker顺序执行），不据此宣称所有生命周期场景通过。

实验预检：reuse1五方法R0共15笔；修正**仅测试事件读取次序**后冻结reuse2，六方法三组共54笔最小预检。预检不进正式统计，旧原始日志保留。正式二进制`5f2ba90...`为旧reuse1，实际正式二进制以`audit/build-reuse2-outcome.json`和每个command.json的binary_sha为准，不能混用。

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
'''
# Replace potentially confusing old binary shorthand with actual immutable hashes.
old=json.loads((P/'audit/build-reuse1-outcome.json').read_text())['sha256'];new=json.loads((P/'audit/build-reuse2-outcome.json').read_text())['sha256']
text=text.replace('正式二进制`5f2ba90...`为旧reuse1，实际正式二进制以`audit/build-reuse2-outcome.json`和每个command.json的binary_sha为准，不能混用。',f'旧预检reuse1二进制SHA `{old}`；正式/三组预检reuse2 SHA `{new}`。每个command.json记录实际binary_sha，二者不混用。')
(P/'README.md').write_text(text)
base=P.parent/'step-45b-full-safe-fresh-benchmark/source/vm';diff=''
for name in ['step35_node.go','step47_bundle.go','step47_test.go']:
 before=(base/name).read_text().splitlines(True)if(base/name).exists()else[];after=(P/'source/vm'/name).read_text().splitlines(True)
 diff+=''.join(difflib.unified_diff(before,after,fromfile='45B/'+name,tofile='47/'+name))
(P/'audit/SOURCE.diff').write_text(diff)
print('REPORT_COMPLETE',len(rows),len(ss),instances,stores)
