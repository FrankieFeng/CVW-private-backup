"""Sequential isolated processes; checkpoint is immutable per-run outcome + raw log."""
from pathlib import Path
import os,json,sys,subprocess
from run import execute,P
os.environ['S41_N']=sys.argv[2] if len(sys.argv)>2 else '8'
cases=sorted(p.name[:-10] for p in (P/'inputs').glob('*-case.json'))
if sys.argv[1]=='pilot': cases=['compute_hashCal','compute_normalCal','exchange_buyNow','identity_callerAddress','fact_saveAndFindByFileHash','erc721_mint']
for b in range(1,4) if sys.argv[1]=='formal' else [0]:
 for i,c in enumerate(cases):
  variants=['R0','F0','F3'];shift=(i+b)%3;variants=variants[shift:]+variants[:shift]
  for v in variants:
   execute(f'{sys.argv[1]}-b{b}-{c}-{v}',sys.argv[1],c,v,batch=str(b))
  subprocess.run([sys.executable,str(P/'scripts'/'analyze47.py')],check=True)
print('COLLECTION_COMPLETE',len(cases),flush=True)
