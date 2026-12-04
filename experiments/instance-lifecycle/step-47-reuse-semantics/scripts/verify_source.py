from pathlib import Path
import json,hashlib
P=Path(__file__).resolve().parents[1]
b=json.loads((P/'audit/build-reuse2-outcome.json').read_text())
for f,h in b['source_hashes'].items():assert hashlib.sha256((P/f).read_bytes()).hexdigest()==h,f
for p in (P/'inputs').glob('*-manifest.json'):
 for a in json.loads(p.read_text())['Artifacts']:assert hashlib.sha256(Path(a['Path']).read_bytes()).hexdigest()==a['SHA256'],str(p)
print('SOURCE_AND_GUEST_HASHES_UNCHANGED')
