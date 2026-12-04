from pathlib import Path
import json,csv,re,statistics as st,itertools,sys
P=Path(__file__).resolve().parents[1]
def q(a,p):
 a=sorted(a);x=(len(a)-1)*p;i=int(x);return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(x-i)
def write(n,a):
 if not a:return
 with (P/n).open('w') as f:
  w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in a for k in r)));w.writeheader();w.writerows(a)
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'))
def parts(r):
 result=dict(r['actual_result']);gas=result.pop('gas_used',0);events=result.pop('contract_event',[])
 rw=dict(r['actual_rwset']);rw.pop('tx_id',None)
 for k in list(rw):
  if isinstance(rw[k],list):rw[k]=sorted(rw[k],key=canon)
 return {'gas':gas,'result':canon([r['status'],result]),'rwset':canon(rw),'events':canon(events),'ledger':r['after_hash'],'initial':r['before_hash']}
def read(label):
 log=(P/'raw_logs'/f'{label}.log').read_text(errors='replace');x=[json.loads(l[7:]) for l in log.splitlines() if l.startswith('STEP47 ')];assert len(x)==1,label
 x=x[0];x['label']=label;x['log']=log;x['outcome']=json.loads((P/'raw_logs'/f'{label}-outcome.json').read_text());return x
xs=[]
for f in sorted((P/'raw_logs').glob('*-outcome.json')):
 o=json.loads(f.read_text());label=o['label']
 if not label.startswith(('pilot-b0-','formal-b')):continue
 if not o['passed']:raise RuntimeError('retained failed process '+label)
 xs.append(read(label))
lookup={(x['case'],x['batch'],x['variant'],x['label'].split('-b')[0]):x for x in xs}
samples=[];traces=[];windows=[];resources=[]
for x in xs:
 phase=x['label'].split('-b')[0];case=x['case'];v=x['variant'];b=x['batch'];o=x['outcome'];es=[e for e in x['events']if e['event']=='invoke_end'];init=json.loads((P/'inputs'/f'{case}-case.json').read_text());expected_children=init.get('expected_children',0)
 assert len(es)==x['n']*(expected_children+1),(x['label'],len(es))
 assert x['detail_enabled']==False and x['accepted']<=32
 assert not any(e.get('native_safety_error')for e in es)
 assert not any(e['event']=='module_prepared'for e in x['events'])
 factories=[]
 for l in x['log'].splitlines():
  m=re.search(r'REUSE_VM tx=(\S+) contract=(\S+) method=(\S+) begin_ns=(\d+) end_ns=(\d+) code=(\d+) gas=(\d+) depth=(\d+)',l)
  if m:factories.append(dict(zip(['tx','contract','method','begin','end','code','gas','depth'],m.groups())))
 ref=lookup.get((case,b,'F0',phase))
 if ref is None:continue
 equivalent=success=0;root_ids=[];hits=0
 for i,r in enumerate(x['receipts']):
  rr=ref['receipts'][i];assert r['tx_id']==rr['tx_id'];a=parts(r);z=parts(rr);assert a['initial']==z['initial']
  eq={k:a[k]==z[k]for k in ['gas','result','rwset','events','ledger']};full=all(eq.values());success+=r['status']==0 and r['actual_result'].get('code',0)==0;equivalent+=full
  calls=[e for e in es if e['tx_id']==r['tx_id']];root=next(e for e in calls if e['depth']==0);children=[e for e in calls if e['depth']>0]
  assert len(children)==expected_children
  assert all(not e['reuse_hit'] and e['newinstance_ns']>0 and e['instance_id']!=root['instance_id']for e in children)
  root_ids.append(root['instance_id']);hits+=root['reuse_hit']
  if v!='R0':assert not root['reuse_hit']
  if case=='exchange_buyNow':assert [(e['contract'],e['method'])for e in children]==[('identity','addWriteList'),('identity','isApprovedUser'),('identity','isApprovedUser'),('erc721','mint'),('erc721','setApprovalForAll2'),('erc721','transferFrom')]
  ref_calls=[e for e in ref['events']if e['event']=='invoke_end' and e['tx_id']==r['tx_id']and e['depth']>0]
  child_equal=[(e['contract'],e['method'],e['gas'],e['code'])for e in children]==[(e['contract'],e['method'],e['gas'],e['code'])for e in ref_calls]
  if v=='F3':assert child_equal,(x['label'],i,'Fresh child difference')
  if v=='F3':assert full,(x['label'],i,eq)
  fr=next(y for y in factories if y['tx']==r['tx_id']and y['depth']=='0')
  cost=min((c for c in x['costs']if c['TxID']==r['tx_id']and c['Contract']==r['contract']),key=lambda c:c['RID']);cs={c['stage']:c for c in cost['Costs']}
  assert cs['runtime_clone']['count']==1 and cs['invoke_input_sha']['count']==1
  if v=='F3':assert 'invoke_snapshot_sha'not in cs and 'prepare_sha'not in cs
  else:assert cs['invoke_snapshot_sha']['count']==1 and cs['prepare_sha']['count']==1
  samples.append(dict(run=x['label'],phase=phase,method=case,variant=v,batch=b,position=i,tx_id=r['tx_id'],runcontract_ms=r['runcontract_wall_ns_not_primary_metric']/1e6,factory_ms=(int(fr['end'])-int(fr['begin']))/1e6,owner_ms=root['invoke_ns']/1e6,callmethod_ms=root['callmethod_ns']/1e6,newinstance_ms=root.get('newinstance_ns',0)/1e6,start_ms=root.get('start_ns',0)/1e6,copy_ms=root.get('copy_ns',0)/1e6,close_ms=root['close_ns']/1e6,reuse_hit=root['reuse_hit'],reuse_index=root['reuse_index'],root_instance_id=root['instance_id'],store_id=root['store_id'],child_count=len(children),child_gas_order_status_equal=child_equal,gas=a['gas'],fresh_gas=z['gas'],gas_delta=a['gas']-z['gas'],status=r['status'],code=r['actual_result'].get('code',0),semantic_equal=full,**{k+'_equal':val for k,val in eq.items()},initial_hash=a['initial'],final_hash=a['ledger'],expected_final_hash=z['ledger'],runtime_clone_ms=cs['runtime_clone']['ns']/1e6,sha_ms=sum(c['ns']for k,c in cs.items()if 'sha'in k)/1e6,prepare_ms=cs['prepare_total']['ns']/1e6))
  for e in calls:traces.append(dict(run=x['label'],phase=phase,position=i,**e))
 if v=='R0':
  assert len(set(root_ids))==1 and hits==x['n']-1,(x['label'],root_ids,hits)
  closures=[e for e in x['events']if e['event']=='root_reuse_closed'];assert len(closures)==1 and closures[0]['uses']==x['n']
 else:assert len(set(root_ids))==x['n']
 windows.append(dict(run=x['label'],phase=phase,method=case,variant=v,batch=b,n=x['n'],repeated_n=x['n']-1,cold_ms=x['cold_ns']/1e6,series_window_ns=x['wall_ns'],repeated_window_ns=x['repeated_lifecycle_ns'],close_series_ms=x['teardown_ns']/1e6,raw_roots_s=x['n']*1e9/x['wall_ns'],repeated_raw_roots_s=(x['n']-1)*1e9/x['repeated_lifecycle_ns'],successful_roots=success,equivalent_roots=equivalent,root_instances=len(set(root_ids)),hits=hits,cpu_ns=x['formal_cpu_ns'],accepted=x['accepted']))
 resources.append(dict(run=x['label'],phase=phase,method=case,variant=v,batch=b,rss_peak_mib=o['rss_peak_mib'],threads_peak=o['threads_peak'],exit_code=o['exit_code'],**o['owner']))
write('SAMPLES.csv',samples);write('CALL_TRACE.csv',traces);write('WINDOWS.csv',windows);write('RESOURCE_SUMMARY.csv',resources)
summary=[];semantics=[];batchrows=[];effects=[]
for method in sorted({s['method']for s in samples if s['phase']=='formal'}):
 row={'method':method}
 for v in ['R0','F0','F3']:
  ss=[s for s in samples if s['phase']=='formal'and s['method']==method and s['variant']==v];a=[s for s in ss if s['position']>0];ws=[w for w in windows if w['phase']=='formal'and w['method']==method and w['variant']==v]
  if not a:continue
  row[v+'_n']=len(ss);row[v+'_repeated_n']=len(a);row[v+'_p50_ms']=st.median(s['runcontract_ms']for s in a);row[v+'_p95_ms']=q([s['runcontract_ms']for s in a],.95);row[v+'_first_p50_ms']=st.median(s['runcontract_ms']for s in ss if s['position']==0);row[v+'_calls_s']=sum(w['repeated_n']for w in ws)*1e9/sum(w['repeated_window_ns']for w in ws);row[v+'_all_calls_s']=sum(w['n']for w in ws)*1e9/sum(w['series_window_ns']for w in ws)
  for w in ws:
   bb=[s for s in a if s['batch']==w['batch']];batchrows.append(dict(method=method,variant=v,batch=w['batch'],repeated_n=len(bb),p50_ms=st.median(s['runcontract_ms']for s in bb),calls_s=w['repeated_raw_roots_s']))
  if v=='R0':
   d={k:sum(not s[k+'_equal']for s in a)for k in ['gas','result','rwset','events','ledger']};classification='matched_observed'if not any(d.values())else('gas_only'if d['gas']and not any(d[k]for k in ['result','rwset','events','ledger'])else'business_difference')
   row['classification']=classification;semantics.append(dict(method=method,classification=classification,repeated_n=len(a),**{k+'_mismatches':val for k,val in d.items()},first_gas=ss[0]['gas'],repeat_gas_values=canon(sorted(set(s['gas']for s in a))),fresh_gas_values=canon(sorted(set(s['fresh_gas']for s in a))),gas_delta_values=canon(sorted(set(s['gas_delta']for s in a))),actual_failures=sum(s['status']!=0 or s['code']!=0 for s in ss),reuse_hits=sum(s['reuse_hit']for s in ss),native_guard_failures=0,trap_and_unseen_inputs='not_tested'))
 summary.append(row)
 for left,right in [('F0','R0'),('F3','R0'),('F0','F3')]:
  aa={(s['batch'],s['position']):s for s in samples if s['phase']=='formal'and s['method']==method and s['variant']==left and s['position']>0};bb={(s['batch'],s['position']):s for s in samples if s['phase']=='formal'and s['method']==method and s['variant']==right and s['position']>0}
  if aa.keys()!=bb.keys()or not aa:continue
  ds={k:aa[k]['runcontract_ms']-bb[k]['runcontract_ms']for k in aa};bm=[st.median(v for (batch,pos),v in ds.items()if batch==b)for b in sorted({k[0]for k in ds})];boot=[st.median(t)for t in itertools.product(bm,repeat=len(bm))]
  effects.append(dict(method=method,contrast=left+'_to_'+right,paired_n=len(ds),batches=len(bm),paired_median_ms=st.median(ds.values()),cluster_batch_median_ci_lo=q(boot,.025),cluster_batch_median_ci_hi=q(boot,.975),positive_fraction=sum(v>0 for v in ds.values())/len(ds),batch_medians_ms=canon(bm)))
write('PERFORMANCE.csv',summary);write('SEMANTICS.csv',semantics);write('BATCHES.csv',batchrows);write('PAIRED_EFFECTS.csv',effects)
print('VERIFIED',len(xs),'processes;',len(samples),'roots;',len(summary),'formal methods; semantics', {k:sum(r['classification']==k for r in semantics)for k in ['matched_observed','gas_only','business_difference']})
