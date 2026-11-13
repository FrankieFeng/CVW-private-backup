import csv,runpy,json
from pathlib import Path
import repeat
P=repeat.P
runner=repeat.runner
runner.EXP=P
reference=P/'NODE_VM_LOG_RESULTS.csv'
if not reference.exists():reference.symlink_to(repeat.OLD.parent/'NODE_VM_LOG_RESULTS.csv')
runpy.run_path(str(repeat.OLD/'finalize.py'),run_name='__main__')
current=list(csv.DictReader((P/'OF_RESULTS.csv').open()))
assert len(current)==4
previous=[r for r in csv.DictReader((repeat.OLD.parent/'OF_RESULTS.csv').open()) if r['method']=='compute.normalCal']
baseline=[r for r in csv.DictReader(reference.open()) if r['contract']=='compute' and r['method']=='normalCal']
refs={r['mode']:float(r['vm_log_tps']) for r in baseline if r['status']=='VALID'}
comparison=[]
for label,rows in [('上一轮 2026-11-13',previous),('本轮单独复测 2026-11-13',current)]:
    item={'batch':label,'Original Reuse (2026-11-12)':refs['BASE-R'],'Original Fresh (2026-11-12)':refs['BASE-F']}
    for v in ['OF0','OF1','OF2','OF3']:
        r=next(r for r in rows if r['variant']==v)
        item[v]=float(r['vm_log_tps']) if r['status']=='VALID' else 'N/A'
    comparison.append(item)
with (P/'COMPARISON.csv').open('w') as f:
    w=csv.DictWriter(f,fieldnames=list(comparison[0]),lineterminator='\n');w.writeheader();w.writerows(comparison)
lines=['# normalCal 单独复测','','同一份四组 binary、Guest、原 Pool 与 Toolkit 配置；只运行 compute.normalCal × OF0–OF3 各一次。','','单位：4-node VM-log TPS。Original Reuse/Fresh 为 2026-11-12 历史参考，未重跑。','','| 批次 | Original Reuse | Original Fresh | OF0 Fresh | OF1 +Copy | OF2 +Arena | OF3 +Copy+Arena |','|---|---:|---:|---:|---:|---:|---:|']
for row in comparison:
    lines.append('| '+' | '.join([row['batch']]+[f'{v:.2f}' if isinstance(v,float) else str(v) for k,v in row.items() if k!='batch'])+' |')
lines+=['','| 组别 | 成功唯一 TxID | VM 行数 | Gas一致 | 创建平均 ms | Get等待平均 ms | 峰值 RSS MiB | 状态 |','|---|---:|---:|---|---:|---:|---:|---|']
for r in current:
    lines.append('| '+' | '.join([r['variant'],r['successful_tx'],r['vm_rows'],r['gas_ok'],f"{float(r['instance_create_mean_ms']):.2f}",f"{float(r['get_wait_mean_ms']):.2f}",f"{int(r['peak_rss_kib'])/1024:.1f}",r['status']])+' |')
lines+=['','本轮结果只作一次复测观察，不据此宣称稳定收益。保留上轮 Arena/Toolkit Guest 构建及 Gas 差异限制。完整数据见 OF_RESULTS.csv、OF_POOL_METRICS.csv；日志与 PID/environment 在 raw_logs/，旧批次未覆盖。']
(P/'SUMMARY.md').write_text('\n'.join(lines)+'\n')
(P/'OF_SUMMARY.md').write_text((P/'OF_SUMMARY.md').read_text().replace('完成 4/28 组','完成 4/4 组'))
print('\n'.join(lines[:11]))
