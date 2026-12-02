"""Extract diagnostic samples after the bounded P3 runs have ended."""
import csv
import json
from pathlib import Path
import subprocess
import sys

run = Path(sys.argv[1]).resolve()
if subprocess.run(
    ["systemctl", "--user", "is-active", "--quiet", "cvw-step53-g-matrix-01"],
    check=False,
).returncode == 0:
    sys.exit("Wait for the active Step53-G service")
with (run / "trials.csv").open(newline="") as f:
    failures = [
        row for row in csv.DictReader(f)
        if row["status"] == "FAILED" and row.get("raw_path")
    ]
prefixes = {
    b"STEP53_G_SUPPLY ": "supply",
    b"STEP53_G_OFFER ": "offer",
    b"VM_ONLY_SHUTDOWN ": "shutdown",
}
for row in failures:
    directory = Path(row["raw_path"]).resolve()
    directory.relative_to(run)
    log = directory / "raw.log"
    if not log.is_file():
        continue
    data = {name: [] for name in prefixes.values()}
    decoder = json.JSONDecoder()
    with log.open("rb") as f:
        for line in f:
            for prefix, key in prefixes.items():
                _, found, payload = line.partition(prefix)
                if found:
                    try:
                        data[key].append(decoder.raw_decode(payload.decode(errors="replace"))[0])
                    except ValueError:
                        pass
    pending = directory / "recovered-diagnostic.json.tmp"
    with pending.open("w") as f:
        json.dump(data, f)
    pending.replace(directory / "recovered-diagnostic.json")
    print(row["method"], row["group"], row["trial"], len(data["supply"]), len(data["offer"]), flush=True)
