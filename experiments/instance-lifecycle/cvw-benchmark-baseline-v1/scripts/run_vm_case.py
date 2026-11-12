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
BINARY = BASE / "binaries/cvw-baseline-v1.test"
NATIVE = VM / "wasmer-go/packaged/lib/linux-amd64/libwasmer.so"


def main():
    if len(sys.argv) != 7:
        raise SystemExit("usage: run_vm_case.py PHASE MODE CONTRACT METHOD N BATCH")
    phase, mode, contract, method, count, batch = sys.argv[1:]
    if phase not in {"preflight", "formal"} or mode not in {"R", "F"}:
        raise SystemExit("invalid phase or mode")
    n = int(count)
    label = f"vm-{phase}-{contract}_{method}-b{batch}-{mode}"
    out = BASE / "raw_logs" / label
    if out.exists():
        raise SystemExit(f"refusing to overwrite {out}")
    out.mkdir(parents=True)
    if not BINARY.is_file() or not NATIVE.is_file():
        raise SystemExit("baseline binary or native library missing")
    env = {
        "LD_LIBRARY_PATH": str(NATIVE.parent),
        "GOMAXPROCS": "8",
        "GOGC": "100",
        "CM_WASMER_FORCE_NO_REUSE": "1" if mode == "F" else "0",
    }
    unit = "cvw-bv1-" + re.sub(r"[^a-z0-9-]", "-", label.lower())[:54]
    cmd = [
        "systemd-run", "--user", "--wait", "--pipe", "--collect", f"--unit={unit}",
        "-p", "MemoryMax=1536M", "-p", "MemorySwapMax=0", "-p", "TasksMax=300",
        "-p", "NoNewPrivileges=yes", "-p", "RestrictAddressFamilies=AF_UNIX",
        "-p", "KillMode=control-group", "-p", "RuntimeMaxSec=120s",
        "-p", "TimeoutStopSec=2s", "-p", "CPUQuota=800%", f"--working-directory={VM}",
    ]
    cmd.extend(f"--setenv={key}={value}" for key, value in env.items())
    cmd.extend([
        str(BINARY), "-test.run=^TestInvoke$", "-test.v", "-test.timeout=112s",
        f"-invoke_contract_method={method}", f"-invoke_contract_name={contract}",
        "-invoke_contract_type=go", f"-invoke_test_time={n}",
    ])
    record = {
        "label": label, "argv": cmd, "mode": f"BASE-{mode}",
        "binary_sha256": hashlib.sha256(BINARY.read_bytes()).hexdigest(),
        "native_sha256": hashlib.sha256(NATIVE.read_bytes()).hexdigest(),
        "limits": {"MemoryMax": "1536MiB", "MemorySwapMax": 0, "TasksMax": 300,
                   "RuntimeMaxSec": 120, "network": "AF_UNIX only"},
    }
    (out / "command.json").write_text(json.dumps(record, indent=2) + "\n")
    started = time.monotonic()
    pid = peak_rss = peak_threads = 0
    seen = set()
    samples = []
    reason = ""
    with (out / "console.log").open("w") as log:
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        while proc.poll() is None:
            if not pid:
                q = subprocess.run(["systemctl", "--user", "show", unit, "-p", "MainPID", "--value"],
                                   capture_output=True, text=True)
                if q.stdout.strip().isdigit():
                    pid = int(q.stdout.strip())
            rss = threads = 0
            if pid:
                seen.add(pid)
                try:
                    status = Path(f"/proc/{pid}/status").read_text()
                    m = re.search(r"^VmRSS:\s+(\d+)", status, re.M)
                    q = re.search(r"^Threads:\s+(\d+)", status, re.M)
                    rss = int(m.group(1)) if m else 0
                    threads = int(q.group(1)) if q else 0
                    peak_rss, peak_threads = max(peak_rss, rss), max(peak_threads, threads)
                except (FileNotFoundError, ProcessLookupError):
                    pass
            elapsed = time.monotonic() - started
            samples.append((elapsed, pid, rss, threads))
            if rss >= 1536 * 1024:
                reason = "RSS_LIMIT"
            elif threads >= 300:
                reason = "TASK_LIMIT"
            elif elapsed > 122:
                reason = "EXTERNAL_TIMEOUT"
            if reason:
                subprocess.run(["systemctl", "--user", "kill", "--signal=SIGABRT", unit], capture_output=True)
                break
            time.sleep(0.025)
        try:
            exit_code = proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            subprocess.run(["systemctl", "--user", "kill", "--signal=SIGKILL", unit], capture_output=True)
            os.killpg(proc.pid, signal.SIGKILL)
            exit_code = proc.wait()
            reason = reason or "FORCED_KILL"
    with (out / "resource.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["elapsed_s", "pid", "rss_kib", "threads"])
        writer.writerows(samples)
    text = (out / "console.log").read_text(errors="replace")
    invocations, summary = [], None
    for line in text.splitlines():
        if "BASELINE_V1_INVOKE " in line:
            try: invocations.append(json.loads(line.split("BASELINE_V1_INVOKE ", 1)[1]))
            except json.JSONDecodeError: pass
        if "BASELINE_V1_SUMMARY " in line:
            try: summary = json.loads(line.split("BASELINE_V1_SUMMARY ", 1)[1])
            except json.JSONDecodeError: pass
    outcome = {
        "label": label, "phase": phase, "mode": f"BASE-{mode}", "contract": contract,
        "method": method, "batch": batch, "planned": n, "exit_code": exit_code,
        "reason": reason, "wall_s": time.monotonic() - started,
        "rss_peak_mib": peak_rss / 1024, "threads_peak": peak_threads,
        "pids": sorted(seen), "pids_gone": all(not Path(f"/proc/{p}").exists() for p in seen),
        "summary": summary, "invocations": invocations,
        "shutdown_status": "PASS" if exit_code == 0 and not reason else "FAIL",
        "goroutine_dump_present": "goroutine" in text.lower() and "test timed out" in text.lower(),
    }
    (out / "outcome.json").write_text(json.dumps(outcome, indent=2) + "\n")
    print(json.dumps({k: v for k, v in outcome.items() if k != "invocations"}))
    if exit_code != 0 or reason or summary is None:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
