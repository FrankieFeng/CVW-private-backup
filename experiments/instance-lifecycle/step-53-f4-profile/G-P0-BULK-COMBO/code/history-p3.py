import csv
import json
import re
from pathlib import Path

root=Path(__file__).resolve().parents[1]
old=root.parent/"B-F4-SINGLE-USE-INVENTORY/raw/p3-b-fix01/formal"
fields=("method","batch","target","setup_mint","init","stock_created","stock_closed","stock_discarded",
        "untagged_prepared_ids","legacy_verification_and_stock","unique_target_ids","all_consumed_closed_once",
        "get_p50_ns","get_p95_ns","get_p99_ns")
with (root/"raw/HISTORICAL_P0_COHORT.csv").open("x",newline="") as f:
 w=csv.DictWriter(f,fields);w.writeheader()
 for m in ("erc721.ownerOf","bigInput.inputSize"):
  for b in (1,2,3):
   d=old/str(b)/m/"P0-4"
   log=(d/"raw.log").read_text()
   rows=[json.loads(l) for l in (d/"receipts.jsonl").read_text().splitlines()]
   txns={r["tx_id"] for r in rows}
   seen=dict(re.findall(r"STEP51_INSTANCE tx=(\S+) id=(\w+)",log))
   created=set(re.findall(r"new instance id: (\w+)",log))
   closed=re.findall(r"CallDeallocate site=CloseInstance instance_id=(\w+)",log)
   u=set(seen.values())
   actions=dict(re.findall(r"invoke vm, tx id:(\w+), .*contractMethod:(\w+),",log))
   plan=json.loads((d/"fixture.json").read_text())
   assert len(txns)==100 and txns<=seen.keys() and len(seen)==len(u)
   oneclose=all(closed.count(i)==1 for i in u)
   extras=seen.keys()-txns
   setup=[actions.get(t) for t in extras]
   assert oneclose and sorted(setup)==sorted(["init_contract"]+["mint"]*len(plan["setup"]))
   leftover=created-set(closed)
   inv,=json.loads((d/"inventory.json").read_text())
   assert len(leftover)==inv["discarded"]==4 and inv["depth"]==0
   w.writerow(dict(method=m,batch=b,target=len(txns),setup_mint=setup.count("mint"),init=setup.count("init_contract"),
              stock_created=inv["produced"],stock_closed=inv["closed"],stock_discarded=inv["discarded"],
              untagged_prepared_ids=" ".join(sorted(leftover)),legacy_verification_and_stock=len(set(closed)-u),
              unique_target_ids=True,all_consumed_closed_once=oneclose,
              **{f"get_{k}":v for k,v in json.loads((d/"target-wait.json").read_text()).items()}))
