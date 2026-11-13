from pathlib import Path
import sys,os,json,hashlib,shutil
P=Path(__file__).resolve().parent
OLD=P.parent
sys.path.insert(0,str(OLD))
import run as runner
runner.P=P
runner.METHODS=['compute.normalCal']
# Reuse the exact previous Toolkit executable and its unchanged path/config.
runner.H=OLD/'harness'
def setup():
    assert not runner.pids(),'existing isolated node processes: do not interrupt'
    manifest=json.loads((OLD/'build_manifest.json').read_text())
    for v in ['OF0','OF1','OF2','OF3']:
        src=OLD/('chainmaker-'+v)
        assert hashlib.sha256(src.read_bytes()).hexdigest()==manifest['binaries'][v]
        dst=P/src.name
        if not dst.exists():dst.symlink_to(src)
    for name in ['source','tps-test']:
        dst=P/name
        if not dst.exists():dst.symlink_to(OLD/name)
    shutil.copy2(OLD/'build_manifest.json',P/'build_manifest.json')
    for i,node in enumerate(runner.NODES,1):
        for tag,file in [('binary',node/'bin/chainmaker'),('native',node/'lib/libwasmer.so')]:
            dest=P/f'previous-org{i}-{tag}'
            if not dest.exists():shutil.copy2(file,dest)
    (P/'BATCH.json').write_text(json.dumps({'method':'compute.normalCal','variants':['OF0','OF1','OF2','OF3'],'original_batch':str(OLD),'reuse_binary':True,'toolkit_sha256':hashlib.sha256((OLD/'tps-test').read_bytes()).hexdigest()},indent=2))
runner.setup=setup
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='archive':runner.archive(Path(os.environ['OF_ARCHIVE_DIR']))
    else:runner.main()
