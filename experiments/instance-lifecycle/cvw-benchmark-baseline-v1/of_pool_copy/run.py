from pathlib import Path
import os, sys, subprocess, shutil, hashlib, json, re, time, csv, signal
P=Path(__file__).resolve().parent
EXP=P.parent
R=Path('/home/frankie/mygitprojects/.worktrees')
CL=R/'chainmaker-baseline-v1'
REL=CL/'build/release'
H=P/'harness'
SRC=R/'cvw-corrected-fresh-37/experiments/instance-lifecycle/corrected-fresh-37methods'
METHODS=['compute.bigNumCal','compute.normalCal','erc721.setApprovalForAll2','erc721.transferFrom','identity.addWriteList','identity.isApprovedUser','raffle.registRaffle']
NODES=sorted(REL.glob('chainmaker-*-wx-org*.chainmaker.org'))
def sha(f): return hashlib.sha256(f.read_bytes()).hexdigest()
def hourly_logs(directory):
    return [f for f in directory.glob('system.log.[0-9]*') if f.name.rsplit('.',1)[-1].isdigit() and not f.is_symlink()]
def log_text(path):
    try:return path.read_text(errors='replace')
    except FileNotFoundError:return ''
def pids():
    result=[]
    for f in Path('/proc').glob('[0-9]*/exe'):
        try:
            path=f.resolve()
            if str(path).startswith(str(REL)) and path.name=='chainmaker': result.append(int(f.parent.name))
        except (OSError,RuntimeError): pass
    return sorted(result)
def archive(out):
    out.mkdir(parents=True,exist_ok=True)
    if (out/'archived.json').exists(): return
    time.sleep(1.2) # final observation flush, after the Toolkit measurement window
    ps=pids()
    for pid in ps:
        try:
            (out/f'pid-{pid}.environ').write_bytes(Path(f'/proc/{pid}/environ').read_bytes().replace(b'\0',b'\n'))
            (out/f'pid-{pid}.maps').write_text('\n'.join(x for x in Path(f'/proc/{pid}/maps').read_text().splitlines() if 'wasmer' in x))
        except OSError: pass
    for i,node in enumerate(NODES,1):
        dest=out/f'org{i}';dest.mkdir(exist_ok=True)
        shutil.copytree(node/'log',dest/'logs',dirs_exist_ok=True)
        if (node/'bin/panic.log').exists(): shutil.copy2(node/'bin/panic.log',dest/'panic.log')
        shutil.copytree(node/'config',dest/'config',dirs_exist_ok=True)
    for f in (H/'config').glob('*.yml'): shutil.copy2(f,out/f.name)
    (out/'archived.json').write_text(json.dumps({'pids':ps,'time':time.time()}))
    if os.environ.get('OF_ARCHIVE_SHUTDOWN')=='1':
        for pid in ps:
            try:os.kill(pid,signal.SIGTERM)
            except ProcessLookupError:pass
        deadline=time.monotonic()+30
        while pids() and time.monotonic()<deadline:time.sleep(.2)
        for i,node in enumerate(NODES,1):
            shutil.copy2(node/'bin/panic.log',out/f'org{i}/shutdown-panic.log')
        (out/'shutdown.json').write_text(json.dumps({'remaining_pids':pids()}))
def cluster(action,env=None,log=None):
    cmd=[str(CL/'scripts'/('cluster_quick_start.sh' if action=='normal' else 'cluster_quick_stop.sh'))]
    if action in ['normal','clean']: cmd.append(action)
    subprocess.run(cmd,cwd=CL/'scripts',env=env,stdout=log or subprocess.DEVNULL,stderr=subprocess.STDOUT,timeout=45)
    if action!='normal':
        deadline=time.monotonic()+30
        while pids() and time.monotonic()<deadline:time.sleep(.2)
        if pids():
            for pid in pids():os.kill(pid,signal.SIGKILL)
            time.sleep(.5)
def target_rows(out,contract,method):
    pattern=re.compile(r'tx id:([a-f0-9]+),\s*contractName:'+re.escape(contract)+r',\s*contractMethod:'+re.escape(method)+r',.*?runtimeContractResult:(\d+)\s*,startTime:(\d+), endTime:(\d+)')
    rows=[]
    for i in range(1,5):
        for f in hourly_logs(out/f'org{i}/logs'):
            for line in log_text(f).splitlines():
                if 'vm_factory.go:438' not in line: continue
                m=pattern.search(line)
                if m: rows.append((i,*m.groups()))
    return rows
def setup():
    if not H.exists():
        shutil.copytree(EXP/'node_harness',H,symlinks=True,ignore=shutil.ignore_patterns('*.log*','sdk.log','experimentlog','test.pcap'))
        for f in H.rglob('*'):
            if f.is_file() and not f.is_symlink() and f.suffix in ['.go','.yml']:
                txt=f.read_text();txt=txt.replace(str(EXP/'node_harness'),str(H));f.write_text(txt)
        claim=H/'contract/claim_demo'
        if claim.is_symlink(): claim.unlink()
        claim.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,GOWORK='off',GOTOOLCHAIN='local',GOMAXPROCS='2')
    with (P/'toolkit-build.log').open('w') as log:
        subprocess.run(['/usr/local/go-version/go1.19.0/bin/go','build','-o',str(P/'tps-test'),'test.go'],cwd=H/'example',env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
    (H/'log/experimentlog').mkdir(parents=True,exist_ok=True)
    for i,node in enumerate(NODES,1):
        for name,path in [('binary',node/'bin/chainmaker'),('native',node/'lib/libwasmer.so')]:
            backup=P/f'previous-org{i}-{name}'
            if not backup.exists(): shutil.copy2(path,backup)
def one(method,variant):
    out=P/'raw_logs'/f'{method}-{variant}'
    if (out/'outcome.json').exists(): return json.loads((out/'outcome.json').read_text())
    assert not out.exists(),'preserve incomplete run: '+str(out)
    out.mkdir(parents=True)
    c,m=method.split('.')
    env=dict(os.environ,CM_WASMER_FORCE_NO_REUSE='1',CM_ORIGINAL_FRESH_COPY='1' if variant in ['OF1','OF3'] else '0',OF_METRICS_DIR=str(out/'metrics'))
    for k in list(env):
        if k.startswith(('CM_SAFE','CM_STEP','CM_REUSE_EXPERIMENT','CM_STATIC_MEMORY_COPY','E38','E39','S45','STEP41','S41_','CM35C')) or k=='GOMAXPROCS':env.pop(k,None)
    cfg=(H/'config/const_config.yml').read_text()
    for key,val in [('contract_method',m),('contract_name',c),('file_name',c)]:cfg=re.sub(key+r': ".*?"',key+': "'+val+'"',cfg)
    (H/'config/const_config.yml').write_text(cfg)
    if variant in ['OF2','OF3']:
        manifest=json.loads((SRC/'inputs'/(f'{c}_{m}-B2-manifest.json')).read_text())
    else:
        guest=Path('/home/frankie/mygitprojects/chainmaker-test-toolkit-master/chainmaker-performance-test/contract/claim_demo')/(c+'-go.wasm')
        manifest={'Artifacts':[{'Contract':c,'Path':str(guest),'SHA256':sha(guest)}]}
    for artifact in manifest['Artifacts']:
        path=Path(artifact['Path'])
        if not path.exists(): path=Path(str(path).replace('/home/frankie/mygitprojects/.worktrees/cvw-step36','/home/frankie/mygitprojects/CVW'))
        assert sha(path)==artifact['SHA256']
        shutil.copy2(path,H/'contract/claim_demo'/(artifact['Contract']+'-go.wasm'))
    reason='';peak=0
    with (out/'cluster.log').open('w') as log:
        cluster('clean',log=log)
        for node in NODES:
            shutil.copy2(P/('chainmaker-'+variant),node/'bin/chainmaker')
            shutil.copy2(P/'source/vm/wasmer-go/packaged/lib/linux-amd64/libwasmer.so',node/'lib/libwasmer.so')
            (node/'bin/panic.log').write_text('')
        cluster('normal',env,log)
        for _ in range(90):
            if len(pids())==4 and all(any('[Core] start blockchain[chain1] success' in log_text(f) for f in hourly_logs(node/'log')) for node in NODES): break
            time.sleep(1)
        else: reason='NODE_START_FAILED'
    ps=pids()
    identity={'method':method,'variant':variant,'pids':ps,'binary_sha':sha(P/('chainmaker-'+variant)),'cvw_commit':json.loads((P/'build_manifest.json').read_text())['cvw_commit'],'guest_manifest':manifest,'native_sha':sha(NODES[0]/'lib/libwasmer.so'),'environment':{k:v for k,v in env.items() if k.startswith(('CM_','E38','E39','S45'))}}
    for pid in ps:
        (out/f'pre-pid-{pid}.environ').write_bytes(Path(f'/proc/{pid}/environ').read_bytes().replace(b'\0',b'\n'))
        assert sha(Path(f'/proc/{pid}/exe'))==identity['binary_sha']
    (out/'identity.json').write_text(json.dumps(identity,indent=2))
    with (out/'resource.csv').open('w') as rf,(out/'toolkit.log').open('w') as log:
        rf.write('timestamp,pid,rss_kib,threads\n')
        if not reason:
            runenv=dict(env,BASELINE_ARCHIVE_SCRIPT=str(P/'archive.sh'),OF_ARCHIVE_DIR=str(out),OF_ARCHIVE_SHUTDOWN='1')
            proc=subprocess.Popen([str(P/'tps-test'),'-pool-drain-timeout-sec','180'],cwd=H,env=runenv,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
            start=time.monotonic();last_check=0
            while proc.poll() is None:
                live=pids()
                for pid in live:
                    try:
                        txt=Path(f'/proc/{pid}/status').read_text();rss=re.search(r'^VmRSS:\s+(\d+)',txt,re.M);threads=re.search(r'^Threads:\s+(\d+)',txt,re.M)
                        rss=int(rss[1]) if rss else 0;peak=max(peak,rss)
                        rf.write(f'{time.time()},{pid},{rss},{threads[1] if threads else 0}\n');rf.flush()
                        if rss>4194304:reason='RSS_LIMIT'
                    except OSError: pass
                archived=(out/'archived.json').exists()
                if not archived and len(live)<4:reason='NODE_EXIT'
                if time.monotonic()-start>600:reason='EXTERNAL_TIMEOUT'
                if not archived and time.monotonic()-last_check>2:
                    last_check=time.monotonic();errors=rows=0
                    for node in NODES:
                        for f in hourly_logs(node/'log'):
                            txt=log_text(f);rows+=len(re.findall('vm_factory.go:438.*contractName:'+c+', contractMethod:'+m+',',txt))
                    if rows>2000:reason='EXCESSIVE_VM_REPLAY'
                if reason:
                    archive(out)
                    os.killpg(proc.pid,signal.SIGTERM)
                    try:proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
                    break
                time.sleep(.5)
            code=proc.wait()
        else:code=-1
    archive(out)
    cluster('stop')
    if not (out/'shutdown.json').exists():
        for i,node in enumerate(NODES,1):shutil.copy2(node/'bin/panic.log',out/f'org{i}/shutdown-panic.log')
        (out/'shutdown.json').write_text(json.dumps({'remaining_pids':pids()}))
    rows=target_rows(out,c,m)
    unique=len(set(r[1] for r in rows if r[2]=='0'))
    log=(out/'toolkit.log').read_text(errors='replace')
    tps=re.findall(r'(?<!C)TPS: ([\d.]+)',log)
    gas=re.findall(r'gas一致性: (true|false)',log)
    ok=bool(rows) and all(r[2]=='0' for r in rows)
    status=reason or ('COMPLETE_CHECK_PENDING' if code==0 and unique==400 and len(rows)==1600 and ok else 'ABNORMAL_INCOMPLETE')
    result=dict(method=method,variant=variant,vm_log_tps=tps[-1] if tps else '',unique_tx=unique,vm_rows=len(rows),gas_ok=gas[-1] if gas else 'unknown',result_ok=ok,peak_rss=peak,status=status)
    (out/'outcome.json').write_text(json.dumps(result,indent=2))
    print(method,variant,status,'rows',len(rows),'unique',unique,flush=True)
    return result
def main():
    setup();results=[]
    try:
        for m in METHODS:
            for v in ['OF0','OF1','OF2','OF3']:
                results.append(one(m,v))
                with (P/'RUNNING_RESULTS.csv').open('w') as f:
                    w=csv.DictWriter(f,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
    finally:
        cluster('stop')
        assert not pids()
        for i,node in enumerate(NODES,1):
            shutil.copy2(P/f'previous-org{i}-binary',node/'bin/chainmaker')
            shutil.copy2(P/f'previous-org{i}-native',node/'lib/libwasmer.so')
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='archive':archive(Path(os.environ['OF_ARCHIVE_DIR']))
    else:main()
