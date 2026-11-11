#!/usr/bin/env python3
"""Read-only source/artifact audit. Does not build, load native code or run guests."""
from pathlib import Path
import csv, datetime, hashlib, json, os, platform, subprocess

BASE = 'c3e8f2cc1479a11450d61e342a93c3b2416b7cff'
EXP = Path(__file__).resolve().parents[1]
ROOT = EXP.parents[2]
VM = ROOT / 'chainmaker/chainmaker-vm-wasmer/vm-wasmer/v2@v2.4.0'
FACTORY = ROOT / 'chainmaker/chainmaker-vm-wasmer/vm/v2@v2.4.0'
TOOL = Path('/home/frankie/mygitprojects/chainmaker-test-toolkit-master/chainmaker-performance-test')
MODULE = Path('/home/frankie/mygitprojects/chainmaker-vm-wasmer')
PRIMARY = Path('/home/frankie/mygitprojects/CVW')
METHODS = [('compute','bigNumCal',295.8),('compute','hashCal',769.6),
 ('compute','normalCal',408.7),('erc721','mint',4077.5),
 ('erc721','setApprovalForAll2',1590.1),('erc721','transferFrom',1590.8),
 ('exchange','buyNow',881.2),('fact','saveAndFindByFileHash',2959.1),
 ('identity','addWriteList',1346.1),('identity','isApprovedUser',1410.3),
 ('raffle','registRaffle',3069.1),('itinerary','saveAndQueryHistory',2077.0)]

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''): h.update(b)
    return h.hexdigest()

def proc(args, cwd=ROOT):
    p = subprocess.run(list(map(str,args)), cwd=cwd, capture_output=True)
    return {'argv':list(map(str,args)), 'cwd':str(cwd), 'exit':p.returncode,
            'stdout':os.fsdecode(p.stdout),'stderr':os.fsdecode(p.stderr)}

def csvwrite(name, headers, rows):
    with (EXP/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=headers,lineterminator='\n');w.writeheader();w.writerows(rows)

def wasm_exports(path):
    b=Path(path).read_bytes()
    assert b[:8] == b'\0asm\x01\0\0\0',str(path)
    def leb(i):
        v=shift=0
        while True:
            x=b[i];i+=1;v|=(x&127)<<shift
            if x<128:return v,i
            shift+=7
            if shift>63:raise ValueError('Invalid LEB')
    i=8;out={}
    while i<len(b):
        section=b[i];size,start=leb(i+1);end=start+size
        if section==7:
            n,j=leb(start)
            for _ in range(n):
                length,j=leb(j);name=b[j:j+length].decode();j+=length
                kind=b[j];index,j=leb(j+1);out[name]={'kind':kind,'index':index}
            assert j==end
        i=end
    return out

def primary_state():
    status=proc(['git','--no-optional-locks','status','--porcelain=v1','-uall'],PRIMARY)
    diff=proc(['git','diff','--binary','HEAD'],PRIMARY)
    return {'head':proc(['git','rev-parse','HEAD'],PRIMARY)['stdout'].strip(),
            'status_sha256':hashlib.sha256(os.fsencode(status['stdout'])).hexdigest(),
            'status_lines':len(status['stdout'].splitlines()),
            'tracked_diff_sha256':hashlib.sha256(os.fsencode(diff['stdout'])).hexdigest()}

def main():
    (EXP/'audit').mkdir(exist_ok=True);(EXP/'raw_logs').mkdir(exist_ok=True)
    before=EXP/'audit/PRIMARY_BEFORE.json'
    if not before.exists():before.write_text(json.dumps(primary_state(),indent=2))
    cmds=[['git','rev-parse','HEAD'],['git','symbolic-ref','HEAD'],
          ['git','show','-s','--format=fuller',BASE],
          ['git','ls-tree',BASE+'^','chainmaker/chainmaker-vm-wasmer'],
          ['git','log','--all','--date=iso-strict','--format=%H %ad %an %s',
           '-S','true || p.shouldDiscard','--',str(VM.relative_to(ROOT)/'vm_pool.go')],
          ['uname','-a'],['df','-B1','/home'],
          ['env','GOROOT=/usr/local/go','/usr/local/go/bin/go','version']]
    records=[proc(a) for a in cmds]
    for args in [ ['git','show','dc8be53a8d40dcfbd343869a340fa810387eba1b:vm-wasmer/v2@v2.4.0/vm_pool.go'],
                  ['git','log','--all','--date=iso-strict','--format=%H %ad %an %s',
                   '-S','true || p.shouldDiscard','--','vm-wasmer/v2@v2.4.0/vm_pool.go'],
                  ['git','log','--follow','--date=iso-strict','--format=%H %ad %an %s',
                   'dc8be53a8d40dcfbd343869a340fa810387eba1b','--','vm-wasmer/v2@v2.4.0/vm_pool.go']]:
        records.append(proc(args,MODULE))
    (EXP/'raw_logs/AUDIT_COMMANDS.json').write_text(json.dumps(records,ensure_ascii=False,indent=2))
    files=[]
    paths=[p for parent in [VM,FACTORY,ROOT/'chainmaker/testdata',ROOT/'chainmaker/testdata-instrument']
           for p in parent.rglob('*') if p.is_file() and p.suffix in ['.go','.mod','.sum','.wasm','.so','.py']]
    for path in sorted(set(paths)):
        rel=path.relative_to(ROOT).as_posix()
        blob=proc(['git','rev-parse',BASE+':'+rel])
        if blob['exit']:continue
        actual=proc(['git','hash-object','--no-filters',str(path)])['stdout'].strip()
        files.append(dict(path=rel,bytes=path.stat().st_size,sha256=sha(path),
                          base_blob=blob['stdout'].strip(),matches_base=actual==blob['stdout'].strip()))
    assert files and all(x['matches_base'] for x in files)
    csvwrite('audit/BASE_FILES.csv',['path','bytes','sha256','base_blob','matches_base'],files)
    external=[]
    wanted=[TOOL/'config/const_config.yml',TOOL/'config/clients.yml',TOOL/'parallel/parallel_claim.go',
            TOOL/'parallel/process_pressure.go',TOOL/'parallel/Init.go',TOOL/'example/test.go',
            TOOL.parent/'readme.txt']
    wanted += list((TOOL/'config').glob('sdk_config[1-4].yml'))
    wanted += [Path('/home/frankie/mygitprojects/chainmaker-go/scripts')/n for n in
               ['prepare.sh','build_release.sh','cluster_quick_start.sh','test/start_four_node.sh']]
    for path in wanted:
        if path.exists():external.append(dict(path=str(path),bytes=path.stat().st_size,sha256=sha(path)))
    csvwrite('audit/EXTERNAL_FILES.csv',['path','bytes','sha256'],external)
    guests=[];exports={}
    for contract in dict.fromkeys(c for c,m,t in METHODS):
        candidates={'baseline_vm':VM/'testdata'/f'{contract}-go.wasm',
                    'baseline_instrument':ROOT/'chainmaker/testdata-instrument'/contract/f'{contract}-go.wasm',
                    'toolkit_candidate':TOOL/'contract/claim_demo'/f'{contract}-go.wasm'}
        for family,path in candidates.items():
            if path.exists():
                key=family+':'+contract;exports[key]=wasm_exports(path)
                guests.append(dict(contract=contract,family=family,path=str(path),bytes=path.stat().st_size,sha256=sha(path)))
    csvwrite('audit/GUESTS.csv',['contract','family','path','bytes','sha256'],guests)
    (EXP/'audit/GUEST_EXPORTS.json').write_text(json.dumps(exports,indent=2))
    matrix=[]
    for c,m,t in METHODS:
        row=dict(contract=c,method=m,reference_tps=t,preflight_required=(c,m) in
                 [('compute','hashCal'),('erc721','mint'),('exchange','buyNow')],
                 baseline_vm_export=exports.get('baseline_vm:'+c,{}).get(m,{}).get('kind')==0,
                 toolkit_export=exports.get('toolkit_candidate:'+c,{}).get(m,{}).get('kind')==0,
                 guest_selection='UNCONFIRMED_HISTORICAL_ARTIFACT',status='NOT_RUN_PHASE1_GATE')
        matrix.append(row)
    csvwrite('METHOD_MATRIX.csv',list(matrix[0]),matrix)
    assert all(x['baseline_vm_export'] for x in matrix)
    # These are method coverage/status records, not transaction samples.
    results=[]
    for c,m,t in METHODS:
        results.append(dict(contract=c,method=m,mode='OriginalPoolReuse',stage='formal',
             status='NOT_RUN',submitted=0,success=0,failure=0,vm_invoke_count=0,
             cmc_wall_ns='',vm_sum_invoke_ns='',cmc_committed_unique_txids=0,
             cmc_committed_tps='',vm_tps='',reference_tps=t,relative_delta='',
             reason='PHASE1_HISTORICAL_PROTOCOL_UNCONFIRMED_AND_ERROR_RECYCLE_GATE'))
    csvwrite('RESULTS.csv',list(results[0]),results)
    csvwrite('POOL_TRACE.csv',['run_id','node','tx_id','contract','method','depth','event',
             'instance_id','native_instance','timestamp_ns','get_count','revert_count','discard_reason'],[])
    csvwrite('RESOURCE_SUMMARY.csv',['run_id','node','phase','timestamp_ns','rss_bytes','threads',
             'goroutines','pool_capacity','pool_size','pool_inventory','grow_count','close_count',
             'pending_revert','refresh_exited','drain_pass'],[])
    # Freeze exact numbered evidence without copying credentials or old results.
    sections=[(VM/'vm_pool.go',[(25,45),(628,680),(1016,1208),(1229,1325)]),
              (VM/'runtime.go',[(44,169)]),(VM/'sim_context.go',[(55,170)]),
              (VM/'vm_instances_manager.go',[(43,180)]),
              (FACTORY/'vm_factory.go',[(390,444)]),
              (FACTORY/'tx_sim_context.go',[(934,1020)]),
              (ROOT/'chainmaker/testdata/exchange/exchange.go',[(30,110)]),
              (TOOL/'parallel/parallel_claim.go',[(133,214),(678,704),(794,817)]),
              (TOOL/'parallel/Init.go',[(260,310),(397,430)]),
              (TOOL/'parallel/process_pressure.go',[(32,43)]),
              (TOOL/'config/const_config.yml',[(1,30)])]
    out=[]
    for path,ranges in sections:
        lines=path.read_text().splitlines()
        for lo,hi in ranges:
            out += [f'\nFILE {path} L{lo}-{hi}\n']+[f'{i}: {lines[i-1]}'.rstrip()+'\n' for i in range(lo,min(hi,len(lines))+1)]
    (EXP/'audit/SOURCE_EXCERPTS.txt').write_text(''.join(out))
    (EXP/'audit/execution.diff').write_text('')
    (EXP/'audit/strategy.diff').write_text('')
    after=primary_state();(EXP/'audit/PRIMARY_AFTER.json').write_text(json.dumps(after,indent=2))
    assert json.loads(before.read_text())==after,'Primary workspace changed during audit'
    manifest=dict(task='CVW Original Pool Reuse — 12 Methods Benchmark',date='2026-11-11',
       timezone='Asia/Shanghai',source_base=BASE,branch='experiment/cvw-original-pool-reuse-12methods',
       worktree=str(ROOT),experiment_dir=str(EXP),stage1='COMPLETE_WITH_BLOCKERS',
       stage2='NOT_RUN_ERROR_RECYCLE_GATE',stage3='NOT_RUN_PROTOCOL_AND_PREFLIGHT_GATE',
       forced_fresh='NOT_RUN_REUSE_NOT_COMPLETED',strategy_switch_applied=False,
       execution_source_changed=False,native_loaded=False,guests_executed=False,
       actual_root_calls=0,actual_child_calls=0,transactions_submitted=0,
       historical_table_protocol_confirmed=False,cmc_historical_config='UNCONFIRMED',
       historical_tps_formula='UNRESOLVED_SUM_VS_SPAN',baseline_files_checked=len(files),
       baseline_files_all_match=True,primary_workspace_unchanged=True,push_performed=False,
       native_candidate_sha256=sha(VM/'wasmer-go/packaged/lib/linux-amd64/libwasmer.so'),
       native_identity_scope='candidate on disk only; not loaded',
       result_rows_are='coverage/status rows, not measured samples',
       blockers=['HISTORICAL_TABLE_CONFIG_AND_FORMULA_NOT_MAPPED',
                 'ORIGINAL_ERROR_THRESHOLD_AND_PANIC_DEFER_ORDER_ALLOW_RECYCLE',
                 'CALLMETHOD_ERROR_OVERWRITTEN_BY_GETGAS_ERROR_VARIABLE',
                 'ORIGINAL_POOL_BACKGROUND_CLOSE_DRAIN_NOT_PROVEN'])
    (EXP/'RUN_MANIFEST.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    print(json.dumps(dict(files_checked=len(files),methods_exported=len(matrix),
                         primary_unchanged=True,stage2='NOT_RUN',stage3='NOT_RUN'),ensure_ascii=False))

if __name__=='__main__':main()
