from pathlib import Path
import csv,json,re,hashlib
from collections import Counter
from run import P,EXP,METHODS,target_rows
VARIANTS=['OF0','OF1','OF2','OF3']
results=[];poolrows=[];correct=[]
for method in METHODS:
    c,m=method.split('.')
    for v in VARIANTS:
        d=P/'raw_logs'/f'{method}-{v}'
        if not (d/'outcome.json').exists():continue
        x=json.loads((d/'outcome.json').read_text());rows=target_rows(d,c,m)
        ids=[set(r[1] for r in rows if r[0]==i and r[2]=='0') for i in range(1,5)]
        unique=len(set.intersection(*ids))
        gas=[]
        for i in range(1,5):
            g=Counter()
            for f in (d/f'org{i}/logs').glob('system.log.[0-9]*'):
                for line in f.read_text(errors='replace').splitlines():
                    z=re.search(r'contractName:'+re.escape(c)+r',\s*contractMethod:'+re.escape(m)+r',\s*runtimeContractResult:(\d+)\s*,\s*gasUsed:(\d+)',line)
                    if z:g[int(z[2])]+=1
            gas.append(g)
            correct.append(dict(method=method,variant=v,node=i,gas_distribution=json.dumps(dict(g),sort_keys=True)))
        gas_ok=bool(gas[0]) and all(sum(g.values())>0 and set(g)==set(gas[0]) and all(g[k]*sum(gas[0].values())==gas[0][k]*sum(g.values()) for k in g) for g in gas)
        stats=[]
        for f in sorted((d/'metrics').glob('*.jsonl')):
            records=[]
            for line in f.read_text().splitlines():
                try:z=json.loads(line)
                except ValueError:continue
                if z['contract']==c:records.append(z)
            if records:
                z=records[-1];stats.append(z);poolrows.append(dict(method=method,variant=v,**z))
        def total(k):return sum(z[k] for z in stats)
        def maximum(k):return max([z[k] for z in stats]+[0])
        gets=total('gets');creates=total('creates')
        wait_mean=total('wait_ns')/gets/1e6 if gets else ''
        create_mean=total('create_ns')/creates/1e6 if creates else ''
        copy_ok=len(stats)==4 and ((v in ['OF1','OF3'] and total('copy_count')==creates and creates>0) or (v in ['OF0','OF2'] and total('copy_count')==0))
        log=(d/'toolkit.log').read_text(errors='replace')
        tool=re.findall(r'第 1 轮测试结果: \{TxNum:(\d+) CTxNum:\d+ TPS:([\d.]+)',log)
        end=max([int(r[4]) for r in rows]+[0]);start=min([int(r[3]) for r in rows]+[2**63-1])
        observed=len(rows)/((end-start)/1e9) if rows and end>start else ''
        status=x['status']
        if status=='COMPLETE_CHECK_PENDING':status='VALID' if unique==400 and len(rows)==1600 and gas_ok and copy_ok and total('create_errors')==0 else 'ABNORMAL_CORRECTNESS'
        if len(rows)>1600 and status=='ABNORMAL_INCOMPLETE':status='ABNORMAL_REPLAY'
        result_ok=bool(rows) and all(r[2]=='0' for r in rows)
        resource=list(csv.DictReader((d/'resource.csv').open()))
        result=dict(method=method,variant=v,vm_log_tps=observed if status=='VALID' else '',status=status,successful_tx=unique,vm_rows=len(rows),gas_ok=gas_ok,result_ok=result_ok,copy_ok=copy_ok,peak_rss_kib=x['peak_rss'],peak_threads=max([int(r['threads']) for r in resource]+[0]),get_count=gets,get_wait_mean_ms=wait_mean,get_wait_max_ms=maximum('wait_max_ns')/1e6,pool_inventory_min=min([z['inventory_min'] for z in stats]+[10]),pool_empty_wait_count=total('empty_waits'),instance_creates=creates,instance_create_mean_ms=create_mean,instance_create_max_ms=maximum('create_max_ns')/1e6,create_errors=total('create_errors'),grow_calls=total('grow_calls'),refill_calls=total('refill_calls'),copy_count=total('copy_count'),tool_vm_rows=int(tool[-1][0]) if tool else '',tool_vm_log_tps=float(tool[-1][1]) if tool else '',observed_vm_log_tps=observed)
        results.append(result)
for name,table in [('OF_RESULTS.csv',results),('OF_POOL_METRICS.csv',poolrows),('OF_CORRECTNESS.csv',correct)]:
    if table:
        with (EXP/name).open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(table[0]),lineterminator='\n');w.writeheader();w.writerows(table)
base=list(csv.DictReader((EXP/'NODE_VM_LOG_RESULTS.csv').open()))
lines=['# Original Forced Fresh：C0 / Arena','','| 方法 | OF0 Original Fresh | OF1 +Copy | OF2 +Arena | OF3 +Copy+Arena | Original Reuse |','|---|---:|---:|---:|---:|---:|']
for method in METHODS:
    vals=[]
    for v in VARIANTS:
        r=next((r for r in results if r['method']==method and r['variant']==v),None)
        vals.append(f"{r['vm_log_tps']:.2f}" if r and r['status']=='VALID' else 'N/A')
    c,m=method.split('.');b=next(r for r in base if r['contract']==c and r['method']==m and r['mode']=='BASE-R')
    vals.append(f"{float(b['vm_log_tps']):.2f}" if b['status']=='VALID' else 'N/A')
    lines.append('| '+' | '.join([method,*vals])+' |')
lines+=['',f"完成 {len(results)}/28 组：{dict(Counter(r['status'] for r in results))}。",'', '指标为 4-node VM-log TPS，归档后的完整四节点目标行数 / 全局最晚 endTime−最早 startTime；Toolkit 现场原值保留于 tool_* 字段。400 唯一 TxID 与正常 1600 VM 行为有效性检查，异常数字仅在 observed_vm_log_tps 保留。','','路径保持 Factory→InstancesManager→vmPool→GetInstance/RevertInstance；所有组 FORCE_NO_REUSE=1。C0 仅解析静态 Data 并编译 NoData Module，在原 NewInstance 后、WASI.Initialize 前恢复；不带 Owner/Artifact、不改变原 Store/WASI/补池/丢弃/关闭。运行库仍为原 dcdfa716...。','','SHA 优化 N/A：正式路径未见实验性 whole-WASM SHA；移植 C0 删除其身份 SHA，仅使用私有 Pool 中 Module 指针与配置绑定，没有增加 whole-WASM SHA。','','OF0/OF1 保留历史 Toolkit Guest；OF2/OF3 使用既有冻结 Arena Guest。两套构件非逐字可重建的同一二进制家族，不能把跨家族差值全部归因 Arena；分别记录 SHA、Gas。Copy 的直接配对是 OF0→OF1 与 OF2→OF3。','','OF_POOL_METRICS.csv 为逐节点累计计数（包含部署/初始补池），OF_RESULTS.csv 给出聚合：Get 平均/最大等待、库存最低值、耗空等待次数、创建平均/最大耗时和数量、grow/refill。计数只做观测，不参与容量或补池决策；每秒写一次日志，各组相同。','','原始日志、PID/environment、binary/Guest 身份和资源轨迹在 of_pool_copy/raw_logs/。未修改用户 dirty 主工作区，未修 Pool 安全问题，未扩方法、未 bootstrap、未 push。']
(EXP/'OF_SUMMARY.md').write_text('\n'.join(lines)+'\n')
if len(results)==28:
    with (EXP/'OF_SUMMARY.md').open('a') as f:
        f.write('\n各组最低库存均为 0，均发生耗空等待。以同 Arena Guest 的 setApprovalForAll2 OF2→OF3 为例，创建均值 3.67→2.36 ms、Get 等待均值 56.75→28.18 ms；plain Guest 的 Copy 并非普遍获益，normalCal/approval/raffle 的 OF1 TPS 低于 OF0。normalCal OF3 低于 OF0，未追加优化。\n')
with (P/'evidence.sha256').open('w') as f:
    for path in sorted((P/'raw_logs').rglob('*')):
        if path.is_file():f.write(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+str(path.relative_to(P))+'\n')
print('runs',len(results),dict(Counter(r['status'] for r in results)))
