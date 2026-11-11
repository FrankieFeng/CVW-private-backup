#!/usr/bin/env python3
"""Validate an audit-only delivery. This never runs the benchmark."""
from pathlib import Path
import csv, json, subprocess
P = Path(__file__).resolve().parents[1]
ROOT = P.parents[2]
BASE = 'c3e8f2cc1479a11450d61e342a93c3b2416b7cff'
def csvrows(name):
    with (P/name).open(newline='') as f:return list(csv.DictReader(f))
required=['README.md','SOURCE_AUDIT.md','PROTOCOL.md','METHOD_MATRIX.csv','RESULTS.csv',
          'POOL_TRACE.csv','CORRECTNESS.md','RESOURCE_SUMMARY.csv','RUN_MANIFEST.json',
          'QUESTIONS_FOR_WANG.md','INPUT_REQUIREMENTS.csv','DIFFERENCES.csv','STOP.json']
assert all((P/n).is_file() for n in required)
matrix=csvrows('METHOD_MATRIX.csv');results=csvrows('RESULTS.csv')
assert len(matrix)==len(results)==12
assert len({(x['contract'],x['method']) for x in results})==12
assert all(x['baseline_vm_export']=='True' for x in matrix)
assert all(x['status']=='NOT_RUN' and x['success']==x['failure']==x['vm_invoke_count']=='0'
           and x['vm_tps']==x['cmc_committed_tps']==x['relative_delta']=='' for x in results)
assert csvrows('POOL_TRACE.csv')==csvrows('RESOURCE_SUMMARY.csv')==[]
files=csvrows('audit/BASE_FILES.csv');assert all(x['matches_base']=='True' for x in files)
guests=csvrows('audit/GUESTS.csv');matches=[]
for contract in {x['contract'] for x in matrix}:
    family={x['family']:x['sha256'] for x in guests if x['contract']==contract}
    assert family['baseline_instrument']==family['toolkit_candidate']
    assert family['baseline_vm']!=family['toolkit_candidate']
    matches.append(contract)
assert json.loads((P/'audit/PRIMARY_BEFORE.json').read_text())==json.loads((P/'audit/PRIMARY_AFTER.json').read_text())
assert (P/'audit/execution.diff').read_bytes()==(P/'audit/strategy.diff').read_bytes()==b''
r=subprocess.run(['git','diff',BASE,'--','chainmaker','test','instrumenter','instrumenter-go',
                  'go.mod','go.sum','go.work','go.work.sum'],cwd=ROOT,capture_output=True,check=True)
assert not r.stdout,'Baseline source changed'
tracked=subprocess.check_output(['git','diff','--name-only',BASE],cwd=ROOT,text=True).splitlines()
assert all(x.startswith('experiments/instance-lifecycle/cvw-original-pool-reuse-12methods/') for x in tracked)
m=json.loads((P/'RUN_MANIFEST.json').read_text())
assert m['actual_root_calls']==m['actual_child_calls']==m['transactions_submitted']==0
assert not m['native_loaded'] and not m['strategy_switch_applied']
out={'required_deliverables':True,'methods':12,'baseline_files_checked':len(files),
     'all_selected_files_match_baseline':True,'instrumented_matches_toolkit':sorted(matches),
     'runtime_source_diff_empty':True,'primary_snapshot_unchanged':True,
     'no_runtime_samples_fabricated':True,'preflight':'NOT_RUN','formal':'NOT_RUN','push':False}
(P/'audit/VALIDATION.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
print(json.dumps(out,ensure_ascii=False))
