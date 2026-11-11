#!/usr/bin/env python3
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[2]
VM = ROOT / "chainmaker/chainmaker-vm-wasmer/vm-wasmer/v2@v2.4.0"
BINARY = BASE / "original-reuse.test"
MANIFEST = BASE / "inputs/local-factory-manifest.json"
NATIVE = VM / "wasmer-go/packaged/lib/linux-amd64/libwasmer.so"


def main():
    if len(sys.argv) != 7:
        raise SystemExit("usage: run_case.py MODE CONTRACT METHOD N CONCURRENCY LABEL")
    mode, contract, method, n, concurrency, label = sys.argv[1:]
    n_int, concurrency_int = int(n), int(concurrency)
    if mode not in {"preflight", "formal"} or not 1 <= n_int <= 100 or concurrency_int not in {1, 4, 8}:
        raise SystemExit("invalid bounded run arguments")
    out = BASE / "raw_logs" / label
    if out.exists():
        raise SystemExit(f"refusing to overwrite {out}")
    out.mkdir(parents=True)
    if not BINARY.is_file() or not MANIFEST.is_file() or not NATIVE.is_file():
        raise SystemExit("binary, manifest, or packaged native library missing")

    env = {
        "LD_LIBRARY_PATH": str(NATIVE.parent),
        "GOMAXPROCS": "8",
        "GOGC": "100",
        "STEP41": "1",
        "EXP_SKIP_HASH": "1",
        "EXP_MODE": mode,
        "EXP_CONTRACT": contract,
        "EXP_METHOD": method,
        "EXP_N": n,
        "EXP_CONCURRENCY": concurrency,
        "EXP_MANIFEST": str(MANIFEST),
        "EXP_OUTPUT": str(out / "receipts"),
    }
    unit = "cvw-opr-" + re.sub(r"[^a-z0-9-]", "-", label.lower())[:55]
    cmd = [
        "systemd-run", "--user", "--wait", "--pipe", "--collect", f"--unit={unit}",
        "-p", "MemoryMax=1536M",
        "-p", "MemorySwapMax=0",
        "-p", "TasksMax=300",
        "-p", "NoNewPrivileges=yes",
        "-p", "RestrictAddressFamilies=AF_UNIX",
        "-p", "KillMode=control-group",
        "-p", "RuntimeMaxSec=120s",
        "-p", "TimeoutStopSec=2s",
        "-p", "CPUQuota=800%",
        f"--working-directory={out}",
    ]
    cmd.extend(f"--setenv={key}={value}" for key, value in env.items())
    cmd.extend([
        str(BINARY),
        "-test.run=^TestOriginalPoolReuseExploratory$",
        "-test.v",
        "-test.timeout=112s",
    ])
    command_record = {
        "argv": cmd,
        "binary_sha256": hashlib.sha256(BINARY.read_bytes()).hexdigest(),
        "native_sha256": hashlib.sha256(NATIVE.read_bytes()).hexdigest(),
        "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        "network_policy": "RestrictAddressFamilies=AF_UNIX; no IP sockets",
        "ledger": "new isolated in-memory ledger in this subprocess",
        "limits": {"memory_bytes": 1536 * 1024 * 1024, "swap_bytes": 0, "tasks": 300, "runtime_seconds": 120},
    }
    (out / "command.json").write_text(json.dumps(command_record, indent=2) + "\n")

    start = time.monotonic()
    pid = 0
    peak_rss_kib = 0
    peak_threads = 0
    reason = ""
    seen_pids = set()
    rows = []
    with (out / "console.log").open("w") as console:
        process = subprocess.Popen(cmd, stdout=console, stderr=subprocess.STDOUT, start_new_session=True)
        while process.poll() is None:
            if not pid:
                query = subprocess.run(
                    ["systemctl", "--user", "show", unit, "-p", "MainPID", "--value"],
                    capture_output=True, text=True,
                )
                if query.stdout.strip().isdigit() and int(query.stdout.strip()) > 0:
                    pid = int(query.stdout.strip())
                    settings = subprocess.run(
                        ["systemctl", "--user", "show", unit, "-p", "MemoryMax", "-p", "MemorySwapMax",
                         "-p", "TasksMax", "-p", "NoNewPrivileges", "-p", "RestrictAddressFamilies",
                         "-p", "KillMode", "-p", "RuntimeMaxUSec", "-p", "CPUQuotaPerSecUSec"],
                        capture_output=True, text=True,
                    )
                    (out / "unit-settings.txt").write_text(settings.stdout)
            rss_kib = threads = 0
            if pid:
                seen_pids.add(pid)
                try:
                    status = Path(f"/proc/{pid}/status").read_text()
                    rss_match = re.search(r"^VmRSS:\s+(\d+)", status, re.M)
                    thread_match = re.search(r"^Threads:\s+(\d+)", status, re.M)
                    rss_kib = int(rss_match.group(1)) if rss_match else 0
                    threads = int(thread_match.group(1)) if thread_match else 0
                    peak_rss_kib = max(peak_rss_kib, rss_kib)
                    peak_threads = max(peak_threads, threads)
                except (FileNotFoundError, ProcessLookupError):
                    pass
            elapsed = time.monotonic() - start
            rows.append((elapsed, pid, rss_kib, threads))
            if rss_kib >= 1536 * 1024:
                reason = "rss reached memory limit"
            elif threads >= 300:
                reason = "thread count reached TasksMax"
            elif elapsed > 122:
                reason = "external wall timeout"
            if reason:
                subprocess.run(["systemctl", "--user", "kill", "--signal=SIGABRT", unit], capture_output=True)
                break
            time.sleep(0.025)
        try:
            exit_code = process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            subprocess.run(["systemctl", "--user", "kill", "--signal=SIGKILL", unit], capture_output=True)
            os.killpg(process.pid, signal.SIGKILL)
            exit_code = process.wait()
            reason = reason or "forced process-group kill"

    with (out / "resource.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["elapsed_s", "pid", "rss_kib", "threads"])
        writer.writerows(rows)
    text = (out / "console.log").read_text(errors="replace")
    events = []
    for line in text.splitlines():
        if line.startswith("ORIGINAL_REUSE "):
            try:
                events.append(json.loads(line[len("ORIGINAL_REUSE "):]))
            except json.JSONDecodeError:
                pass
    outcome = {
        "label": label,
        "mode": mode,
        "contract": contract,
        "method": method,
        "n": n_int,
        "concurrency": concurrency_int,
        "exit_code": exit_code,
        "reason": reason,
        "wall_s": time.monotonic() - start,
        "rss_peak_mib": peak_rss_kib / 1024,
        "threads_peak": peak_threads,
        "pids": sorted(seen_pids),
        "pids_gone": all(not Path(f"/proc/{value}").exists() for value in seen_pids),
        "events": events,
        "goroutine_dump_present": "GOROUTINE_DUMP" in text,
        "oom_or_task_kill": "oom-kill" in text.lower() or "resources" in text.lower(),
    }
    (out / "outcome.json").write_text(json.dumps(outcome, indent=2) + "\n")
    print(json.dumps({key: value for key, value in outcome.items() if key != "events"}))
    if exit_code != 0 or reason:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
