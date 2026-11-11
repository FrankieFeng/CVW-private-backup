#!/usr/bin/env python3
import json
from pathlib import Path
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parents[1]
RUNNER = BASE / "scripts/run_case.py"
CASES = [
    ("compute", "bigNumCal"),
    ("compute", "hashCal"),
    ("compute", "normalCal"),
    ("erc721", "mint"),
    ("erc721", "setApprovalForAll2"),
    ("erc721", "transferFrom"),
    ("exchange", "buyNow"),
    ("fact", "saveAndFindByFileHash"),
    ("identity", "addWriteList"),
    ("identity", "isApprovedUser"),
    ("raffle", "registRaffle"),
    ("itinerary", "saveAndQueryHistory"),
]


def main():
    started = time.monotonic()
    deadline = started + 28 * 60
    results = []
    for concurrency in (1, 4, 8):
        for contract, method in CASES:
            label = f"formal-{contract}-{method}-c{concurrency}"
            if time.monotonic() >= deadline:
                results.append({"label": label, "status": "SKIPPED_TOTAL_DEADLINE"})
                continue
            begin = time.monotonic()
            process = subprocess.run(
                [sys.executable, str(RUNNER), "formal", contract, method, "100", str(concurrency), label],
                cwd=BASE,
                capture_output=True,
                text=True,
            )
            row = {
                "label": label,
                "status": "COMPLETED" if process.returncode == 0 else "FAILED_RETAINED",
                "returncode": process.returncode,
                "wall_s": time.monotonic() - begin,
                "stdout": process.stdout.strip(),
                "stderr": process.stderr.strip(),
            }
            results.append(row)
            print(json.dumps({key: value for key, value in row.items() if key not in {"stdout", "stderr"}}), flush=True)
    manifest = {
        "started_monotonic": started,
        "total_wall_s": time.monotonic() - started,
        "deadline_s": 28 * 60,
        "results": results,
    }
    (BASE / "raw_logs/matrix-run.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
