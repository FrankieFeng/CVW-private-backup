#!/usr/bin/env python3
import json
from pathlib import Path
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parents[1]
RUNNER = BASE / "scripts/run_vm_case.py"
CASES = [
    ("bigInput", "inputSize"), ("bigInput", "inputSizeMulti"), ("bigInput", "ioHeavy"),
    ("compute", "bigNumCal"), ("compute", "hashCal"), ("compute", "normalCal"),
    ("erc721", "accountTokens"), ("erc721", "approve"), ("erc721", "balanceOf"),
    ("erc721", "getApproved"), ("erc721", "mint"), ("erc721", "mint2"),
    ("erc721", "name"), ("erc721", "ownerOf"), ("erc721", "setApprovalForAll2"),
    ("erc721", "symbol"), ("erc721", "tokenLatestTxInfo"), ("erc721", "tokenMetadata"),
    ("erc721", "tokenURI"), ("erc721", "transferFrom"), ("exchange", "buyNow"),
    ("fact", "findByFileHash"), ("fact", "save"), ("fact", "saveAndFindByFileHash"),
    ("identity", "addWriteList"), ("identity", "address"), ("identity", "alterAdminAddress"),
    ("identity", "callerAddress"), ("identity", "isApprovedUser"), ("identity", "removeWriteList"),
    ("itinerary", "queryHistory"), ("itinerary", "save"), ("itinerary", "saveAndQueryHistory"),
    ("raffle", "query"), ("raffle", "raffle"), ("raffle", "registRaffle"),
    ("raffle", "registerAll"),
]


def preflight_passed(contract, method):
    for mode in ("R", "F"):
        path = BASE / "raw_logs" / f"vm-preflight-{contract}_{method}-b0-{mode}" / "outcome.json"
        if not path.exists():
            return False
        data = json.loads(path.read_text())
        summary = data.get("summary") or {}
        if data.get("shutdown_status") != "PASS" or summary.get("success") != summary.get("attempted"):
            return False
    return (contract, method) not in {("exchange", "buyNow"), ("identity", "callerAddress")}


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in {"preflight", "formal"}:
        raise SystemExit("usage: run_vm_matrix.py preflight|formal")
    phase = sys.argv[1]
    plans = []
    if phase == "preflight":
        for index, case in enumerate(CASES):
            order = ("R", "F") if index % 2 == 0 else ("F", "R")
            for mode in order:
                plans.append((case, mode, "0", 2))
    else:
        for batch, order in (("1", ("R", "F")), ("2", ("F", "R")), ("3", ("R", "F"))):
            cases = CASES if batch != "2" else list(reversed(CASES))
            for case in cases:
                if preflight_passed(*case):
                    for mode in order:
                        plans.append((case, mode, batch, 100))
    started = time.monotonic()
    records = []
    for (contract, method), mode, batch, count in plans:
        begin = time.monotonic()
        proc = subprocess.run([sys.executable, str(RUNNER), phase, mode, contract, method,
                               str(count), batch], cwd=BASE, capture_output=True, text=True)
        row = {"contract": contract, "method": method, "mode": mode, "batch": batch,
               "returncode": proc.returncode, "wall_s": time.monotonic() - begin,
               "stdout": proc.stdout.strip(), "stderr": proc.stderr.strip()}
        records.append(row)
        print(json.dumps({k: v for k, v in row.items() if k not in {"stdout", "stderr"}}), flush=True)
    manifest = {"phase": phase, "started_monotonic": started,
                "total_wall_s": time.monotonic() - started, "records": records}
    (BASE / "raw_logs" / f"vm-{phase}-matrix.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
