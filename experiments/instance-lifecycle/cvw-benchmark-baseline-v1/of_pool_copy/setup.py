from pathlib import Path
import subprocess, shutil, os, json, hashlib
P=Path(__file__).resolve().parent
R=Path('/home/frankie/mygitprojects/.worktrees')
N=R/'chainmaker-of-copy'
SRC=P/'source/vm'
ORIGINAL=R/'cvw-original-pool-reuse-12methods/chainmaker/chainmaker-vm-wasmer/vm-wasmer/v2@v2.4.0'
SRC.mkdir(parents=True,exist_ok=True)
for f in ORIGINAL.iterdir():
    target=SRC/f.name
    if target.exists():continue
    if f.is_dir():shutil.copytree(f,target,symlinks=True)
    else:shutil.copy2(f,target)
GO='/usr/local/go-version/go1.19.0/bin/go'
P.mkdir(exist_ok=True)
shim=N/'.of-deps/vm'
shim.mkdir(parents=True,exist_ok=True)
for f in SRC.iterdir():
    if f.name in ['go.mod','go.sum','.gitignore'] or f.name.startswith('default.log'): continue
    dst=shim/f.name
    if not dst.exists() and not dst.is_symlink(): dst.symlink_to(f)
shutil.copy2(SRC/'go.mod',shim/'go.mod')
shutil.copy2(SRC/'go.sum',shim/'go.sum')
subprocess.run([GO,'mod','edit','-go=1.19'],cwd=shim,check=True)
subprocess.run([GO,'mod','edit','-replace=chainmaker.org/chainmaker/vm-wasmer/v2='+str(shim)],cwd=N,check=True)
env=dict(os.environ,GOWORK='off',GOTOOLCHAIN='local',GOMAXPROCS='2',GOPROXY='off')
lib=SRC/'wasmer-go/packaged/lib/linux-amd64'
assert hashlib.sha256((lib/'libwasmer.so').read_bytes()).hexdigest()=='dcdfa7164c58856f6e0c01597fd52c9a4c5f7da772751e3a874f7333612c3db9'
env['CGO_LDFLAGS']='-L'+str(lib)
env['LD_LIBRARY_PATH']=str(lib)
for variant in ['OF0','OF1','OF2','OF3']:
    out=P/('chainmaker-'+variant)
    if out.exists(): continue
    with (P/('build-'+variant+'.log')).open('w') as log:
        cmd=[GO,'build','-buildvcs=false','-mod=mod','-p=2','-ldflags=-X chainmaker.org/chainmaker-go/module/blockchain.GitBranch=experiment/original-fresh-copy-'+variant,'-o',str(out),'./main']
        result=subprocess.run(cmd,cwd=N,env=env,stdout=log,stderr=subprocess.STDOUT)
    print(variant,'build exit',result.returncode,flush=True)
    if result.returncode: raise SystemExit(result.returncode)
manifest={'cvw_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=R/'cvw-original-pool-reuse-12methods',text=True).strip(),'vm_source':str(SRC),'node_base':'e61ce2baf9777fb413f88d864ae7ff4f49053292','binaries':{v:hashlib.sha256((P/('chainmaker-'+v)).read_bytes()).hexdigest() for v in ['OF0','OF1','OF2','OF3']},'native':str(lib/'libwasmer.so'),'sha_optimization':'N/A; no whole-WASM SHA added'}
(P/'build_manifest.json').write_text(json.dumps(manifest,indent=2))
