#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
p=wssy-p3:cvw-step53-followups-20261202/step-53-f4-profile/G-P0-BULK-COMBO
rsync -az -e 'ssh -o BatchMode=yes -o ConnectTimeout=8' "$p/PATCH.diff" .
rsync -az -e 'ssh -o BatchMode=yes -o ConnectTimeout=8' "$p/raw/build/" raw/build/
rsync -az --prune-empty-dirs -e 'ssh -o BatchMode=yes -o ConnectTimeout=8' \
 --include='*/' --include='HISTORICAL_P0_COHORT.csv' --include='*.csv' \
 --include='identity.json' --include='result.json' --include='parity.json' \
 --include='lifecycle.json' --include='recovered-diagnostic.json' --include='inventory-audit.json' --include='supervisor.json' \
 --include='supervisor.log' --include='command.json' --include='cgroup.json' \
 --include='supply.json' --include='offer.json' --include='open-latency.json' --include='open-parity.json' \
 --include='host-samples.jsonl' --include='environment.txt' --exclude='*' "$p/raw/" raw/
python3 -B code/summarize.py
