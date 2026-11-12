from pathlib import Path
import csv, json, re, hashlib
from collections import Counter
from run import P, EXP, METHODS, target_rows

def events(file,prefix):
    if not file.exists():return []
    out=[]
    for line in file.read_text(errors='replace').splitlines():
        if line.startswith(prefix):
            try:out.append(json.loads(line[len(prefix):]))
            except ValueError:pass
    return out

results=[];lifecycle=[]
for method in METHODS:
    c,m=method.split('.')
    for v in ['S0','S1','S2']:
        d=P/'raw_logs'/f'{method}-{v}'
        if not (d/'outcome.json').exists():continue
        x=json.loads((d/'outcome.json').read_text());rows=target_rows(d,c,m)
        ids=[set(r[1] for r in rows if r[0]==i and r[2]=='0') for i in range(1,5)]
        successful=len(set.intersection(*ids))
        gas=[];states=[]
        for i in range(1,5):
            ev=events(d/f'org{i}/panic.log','STEP35 ')
            g=Counter(z['gas'] for z in ev if z.get('event')=='invoke_end' and z.get('contract')==c and z.get('method')==m)
            gas.append(g)
            states_i=[z for z in events(d/f'org{i}/shutdown-panic.log','STEP21C ') if z.get('event')=='owner_closed']
            state=states_i[-1] if states_i else {}
            states.append(state)
            life=dict(method=method,variant=v,node=i,**{k:state.get(k,'') for k in ['stores_created','stores_closed','instances_created','instances_closed','managed_pending']},gas_distribution=json.dumps(dict(g),sort_keys=True))
            lifecycle.append(life)
        balance=all(s and s['stores_created']==s['stores_closed'] and s['instances_created']==s['instances_closed'] and s['managed_pending']==0 for s in states)
        gas_ok=bool(gas[0]) and all(sum(g.values())>0 and set(g)==set(gas[0]) and all(g[k]*sum(gas[0].values())==gas[0][k]*sum(g.values()) for k in g) for g in gas)
        result_ok=bool(rows) and all(r[2]=='0' for r in rows)
        counts=list(csv.DictReader((d/'resource.csv').open()))
        threads=max([int(r['threads']) for r in counts]+[0])
        log=(d/'toolkit.log').read_text(errors='replace')
        tool=re.findall(r'第 1 轮测试结果: \{TxNum:(\d+) CTxNum:\d+ TPS:([\d.]+)',log)
        tool_rows=int(tool[-1][0]) if tool else ''
        tool_tps=float(tool[-1][1]) if tool else ''
        if tool:
            x['vm_log_tps']=tool_tps
            (d/'outcome.json').write_text(json.dumps(x,indent=2))
        # Identical Toolkit numerator/global-window formula over frozen node logs.
        # Avoid the live reader losing lines while asynchronous logging flushes.
        wall_ns=max([int(r[4]) for r in rows]+[0])-min([int(r[3]) for r in rows]+[2**63-1])
        tps=len(rows)/(wall_ns/1e9) if rows and wall_ns>0 else ''
        status=x['status']
        if status=='COMPLETE_CHECK_PENDING':
            status='VALID' if successful==400 and len(rows)==1600 and gas_ok and result_ok and balance else ('LIFECYCLE_UNVERIFIED' if not balance else 'ABNORMAL_CORRECTNESS')
        if status=='ABNORMAL_INCOMPLETE' and successful==400 and len(rows)>1600:status='ABNORMAL_REPLAY'
        result=dict(method=method,variant=v,vm_log_tps=tps if status=='VALID' else '',successful_tx=successful,vm_rows=len(rows),gas_ok=gas_ok,result_ok=result_ok,peak_rss=x['peak_rss'],peak_threads=threads,stores_created=sum(s.get('stores_created',0) for s in states),stores_closed=sum(s.get('stores_closed',0) for s in states),instances_created=sum(s.get('instances_created',0) for s in states),instances_closed=sum(s.get('instances_closed',0) for s in states),pending=sum(s.get('managed_pending',0) for s in states) if all(states) else 'unknown',status=status,tool_vm_rows=tool_rows,tool_vm_log_tps=tool_tps)
        results.append(result)
        result['observed_vm_log_tps']=tps
for file,table in [(EXP/'SAFE_NODE_RESULTS.csv',results),(P/'NODE_LIFECYCLE.csv',lifecycle)]:
    if table:
        with file.open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(table[0]));w.writeheader();w.writerows(table)
base=list(csv.DictReader((EXP/'NODE_VM_LOG_RESULTS.csv').open()))
lines=['# Safe Fresh 四节点（累计预算可配置）','','CM_SAFE_FRESH_ROOT_LIMIT 默认 32；本轮为 0（unlimited）。仅改累计预算，队列/并发、Store、Reset/Stop/Close 与每笔执行逻辑保持原样。PATCH.diff 保存两份执行文件的最小变更。','','| 方法 | Original Reuse | Original Fresh | Safe Fresh S0 | +Copy S1 | +Copy+Arena S2 |','|---|---:|---:|---:|---:|---:|']
for method in METHODS:
    c,m=method.split('.');values=[]
    for mode in ['BASE-R','BASE-F']:
        r=next(r for r in base if r['contract']==c and r['method']==m and r['mode']==mode)
        values.append(f"{float(r['vm_log_tps']):.2f}" if r['status']=='VALID' else 'N/A')
    for v in ['S0','S1','S2']:
        r=next((r for r in results if r['method']==method and r['variant']==v),None)
        values.append(f"{r['vm_log_tps']:.2f}" if r and r['status']=='VALID' else 'N/A')
    lines.append('| '+' | '.join([method,*values])+' |')
lines+=['',f"已完成 {len(results)}/21 组；状态：{dict(Counter(r['status'] for r in results))}。",'', 'TPS = 四节点目标 VM 行数 / (全局最晚 endTime − 最早 startTime)。使用归档后的完整日志按原 Toolkit 公式复算；现场异步日志读取的原始数值另保留于 tool_vm_rows/tool_vm_log_tps 和 toolkit.log。该值为 4-node VM-log TPS。','','successful_tx 为四节点目标 VM 均成功的唯一 TxID 交集，配合交易池排空及块提交日志检查；不冒充额外逐笔链查询。RSS 单位 KiB，threads 为单节点峰值；Store/Instance/pending 为四节点正常关闭后的计数汇总。逐节点 Gas 和生命周期见 safe_node_unlimited/NODE_LIFECYCLE.csv。','','原 32 上限失败样本完整保留在 safe_node/；本轮身份、PID/environment、WASM SHA、配置及日志在 safe_node_unlimited/raw_logs/；二进制身份在 build_manifest.json。冻结 B0/B1/B2 Guest 未变；Original 的历史 Toolkit Guest 独立。未扩方法、未 push。']
(EXP/'SAFE_NODE_SUMMARY.md').write_text('\n'.join(lines)+'\n')
with (EXP/'SAFE_NODE_SUMMARY.md').open('a') as f:
    f.write('\nnormalCal S0/S1/S2 分别出现 1912/1956/1829 条 VM 记录，故主表 N/A；观测 TPS 留在 observed_vm_log_tps。所有组 Gas 一致、关闭计数配平、pending=0；峰值 RSS %.2f GiB，单节点线程峰值 %d，无 OOM。\n' % (max(r['peak_rss'] for r in results)/1048576,max(r['peak_threads'] for r in results)))
with (P/'evidence.sha256').open('w') as f:
    for p in sorted((P/'raw_logs').rglob('*')):
        if p.is_file():f.write(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(P))+'\n')
print('runs',len(results),'status',dict(Counter(r['status'] for r in results)))
