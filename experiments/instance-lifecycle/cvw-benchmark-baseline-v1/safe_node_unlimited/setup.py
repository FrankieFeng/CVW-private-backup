from pathlib import Path
import subprocess, shutil, os, json, hashlib
P=Path(__file__).resolve().parent
R=Path('/home/frankie/mygitprojects/.worktrees')
N=R/'chainmaker-safe-node-7'
SRC=P/'source/vm'
ORIGINAL=R/'cvw-corrected-fresh-37/experiments/instance-lifecycle/corrected-fresh-37methods/source/vm'
SRC.mkdir(parents=True,exist_ok=True)
for f in ORIGINAL.iterdir():
    target=SRC/f.name
    if target.exists():continue
    if f.is_dir():shutil.copytree(f,target,symlinks=True)
    else:shutil.copy2(f,target)
GO='/usr/local/go-version/go1.25.0/bin/go'
P.mkdir(exist_ok=True)
shim=N/'.safe-unlimited-deps/vm'
shim.mkdir(parents=True,exist_ok=True)
for f in SRC.iterdir():
    if f.name in ['go.mod','go.sum','.gitignore'] or f.name.startswith('default.log'): continue
    dst=shim/f.name
    if not dst.exists() and not dst.is_symlink(): dst.symlink_to(f)
shutil.copy2(SRC/'go.mod',shim/'go.mod')
shutil.copy2(SRC/'go.sum',shim/'go.sum')
subprocess.run([GO,'mod','edit','-go=1.24'],cwd=shim,check=True)
subprocess.run([GO,'mod','edit','-replace=chainmaker.org/chainmaker/vm-wasmer/v2='+str(shim)],cwd=N,check=True)
subprocess.run([GO,'mod','edit','-replace=chainmaker.org/chainmaker/store/v2=/home/frankie/mygitprojects/CVW/experiments/instance-lifecycle/step-36-e2e-copy-acopy/source/store'],cwd=N,check=True)
for spec in ['github.com/lucas-clemente/quic-go=chainmaker.org/third_party/quic-go@v1.2.3','github.com/marten-seemann/qtls-go1-19=chainmaker.org/third_party/qtls-go1-19@v1.1.0','github.com/marten-seemann/qtls-go1-20=chainmaker.org/third_party/qtls-go1-20@v0.0.0-20250701072625-cdc938ae5cd5']:
    subprocess.run([GO,'mod','edit','-replace='+spec],cwd=N,check=True)
env=dict(os.environ,GOWORK='off',GOTOOLCHAIN='local',GOMAXPROCS='2',GOPROXY='off')
lib=R/'native-step35b/target-step35b/release'
assert hashlib.sha256((lib/'libwasmer.so').read_bytes()).hexdigest()=='56b236ce1772b805819aec7c10eb417cd62bf0c6ee2c9b581e651f746bec17dc'
env['CGO_LDFLAGS']='-L'+str(lib)
env['LD_LIBRARY_PATH']=str(lib)
for variant in ['S0','S1','S2']:
    out=P/('chainmaker-'+variant)
    if out.exists(): continue
    with (P/('build-'+variant+'.log')).open('w') as log:
        cmd=[GO,'build','-buildvcs=false','-mod=mod','-p=2','-ldflags=-checklinkname=0 -X chainmaker.org/chainmaker-go/module/blockchain.GitBranch=experiment/safe-node-7-'+variant,'-o',str(out),'./main']
        result=subprocess.run(cmd,cwd=N,env=env,stdout=log,stderr=subprocess.STDOUT)
    print(variant,'build exit',result.returncode,flush=True)
    if result.returncode: raise SystemExit(result.returncode)
manifest={'cvw_commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=R/'cvw-corrected-fresh-37',text=True).strip(),'vm_source':str(SRC),'node_base':'e61ce2baf9777fb413f88d864ae7ff4f49053292','binaries':{v:hashlib.sha256((P/('chainmaker-'+v)).read_bytes()).hexdigest() for v in ['S0','S1','S2']},'native':str(lib/'libwasmer.so')}
(P/'build_manifest.json').write_text(json.dumps(manifest,indent=2))
