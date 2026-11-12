from pathlib import Path
import csv, json, re, hashlib
from collections import Counter
from run import P, EXP, METHODS, target_rows
results=[]
for method in METHODS:
    c,m=method.split('.')
    for v in ['S0','S1','S2']:
        d=P/'raw_logs'/f'{method}-{v}'
        x=json.loads((d/'outcome.json').read_text())
        rows=target_rows(d,c,m)
        # Conservative completion count: successful target VM execution observed
        # on all four nodes, not a union of partial successes across nodes.
        ids=[set(r[1] for r in rows if r[0]==i and r[2]=='0') for i in range(1,5)]
        x['unique_tx']=len(set.intersection(*ids))
        gas=[]
        for i in range(1,5):
            g=Counter()
            for f in (d/f'org{i}/logs').glob('system.log.[0-9]*'):
                for line in f.read_text(errors='replace').splitlines():
                    z=re.search(r'contractName:'+re.escape(c)+r',\s*contractMethod:'+re.escape(m)+r',\s*runtimeContractResult:(\d+)\s*,\s*gasUsed:(\d+)',line)
                    if z:g[int(z[2])]+=1
            if not g:
                for line in (d/f'org{i}/panic.log').read_text(errors='replace').splitlines():
                    if not line.startswith('STEP35 '):continue
                    try:z=json.loads(line[7:])
                    except ValueError:continue
                    if z.get('event')=='invoke_end' and z.get('contract')==c and z.get('method')==m:g[z['gas']]+=1
            gas.append(g)
        x['gas_ok']=bool(gas[0]) and all(g==gas[0] for g in gas)
        if x['status']!='VALID':x['result_ok']=False
        results.append(x)
with (EXP/'SAFE_NODE_RESULTS.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=['method','variant','vm_log_tps','unique_tx','vm_rows','gas_ok','result_ok','peak_rss','status']);w.writeheader();w.writerows(results)
base=list(csv.DictReader((EXP/'NODE_VM_LOG_RESULTS.csv').open()))
lines=['# Safe Fresh 四节点测试','', '7 方法 × S0/S1/S2 共 21 组已实际启动四节点并运行 Toolkit test.go。', '', '| 方法 | Original Reuse | Original Fresh | Safe Fresh S0 | +Copy S1 | +Copy+Arena S2 |','|---|---:|---:|---:|---:|---:|']
for method in METHODS:
    c,m=method.split('.')
    original=[]
    for mode in ['BASE-R','BASE-F']:
        r=next(r for r in base if r['contract']==c and r['method']==m and r['mode']==mode)
        original.append(f"{float(r['vm_log_tps']):.2f}" if r['status']=='VALID' else 'N/A')
    safe=[]
    for v in ['S0','S1','S2']:
        r=next(r for r in results if r['method']==method and r['variant']==v)
        safe.append(f"{float(r['vm_log_tps']):.2f}" if r['status']=='VALID' else 'N/A')
    lines.append('| '+ ' | '.join([method,*original,*safe])+' |')
lines+=['', 'TPS 使用原 Toolkit 的四节点目标 VM 日志数 / 全局 VM 起止窗口。三组均启用 SHA-only；S0 Copy 关，S1 Copy C0，S2 同源 Arena Guest + Copy C0。', '', '21 组均在原安全 Owner 累计接纳 32 次后触发拒绝和重试，按资源规则终止当前组并继续下一组。没有一组完成 400 笔及正常 1600 条 VM 记录，因此 Safe TPS 全记 N/A。未修改 Owner 上限、Runtime、Copy、Arena、Gas 或 Guest。', '', '`unique_tx` 是四节点均观测到目标方法成功执行的 TxID 交集，仅作异常进度；未据此宣称链上提交完成。`peak_rss` 单位 KiB。Gas 是终止前已归档分布的比较；不完整运行即使 Gas 相同也不算通过。', '', '源码、三个 binary SHA：`safe_node/build_manifest.json`。每组 Guest SHA、配置、四节点 PID/environment、binary/native maps、system/panic 日志、资源轨迹：`safe_node/raw_logs/<method>-<variant>/`。', '', '构建使用既有 Go1.25 与 node-step39c 的 quic/qtls 依赖版本、`-checklinkname=0` 兼容旧节点依赖；VM 源码通过 symlink 原样引用 corrected-fresh-37methods。节点环境在完成后停止并恢复前一轮二进制与 native 库。未扩展方法，未 push。']
(EXP/'SAFE_NODE_SUMMARY.md').write_text('\n'.join(lines)+'\n')
with (P/'evidence.sha256').open('w') as f:
    for p in sorted((P/'raw_logs').rglob('*')):
        if p.is_file():f.write(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+str(p.relative_to(P))+'\n')
print('runs',len(results),'status',dict(Counter(r['status'] for r in results)))
