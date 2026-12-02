"""Archive live cgroup charges for the active G open-loop workers."""
import csv
from pathlib import Path
import subprocess
import sys
import time

run = Path(sys.argv[1]).resolve()
fields = (
    "wall_ns", "trial", "pid", "memory_current", "memory_peak",
    "anon", "file", "kernel", "file_dirty", "file_writeback", "pgscan", "pgsteal",
    "memory_max_events", "oom", "oom_kill", "pids_current", "pids_max_events",
    "cpu_usage_usec",
)
deadline = time.monotonic() + 1800
def counts(path):
    return dict(line.split() for line in path.read_text().splitlines())

with (run / "live-cgroup.csv").open("x", newline="") as output:
    w = csv.DictWriter(output, fields)
    w.writeheader()
    while time.monotonic() < deadline:
        service = subprocess.run(
            ["systemctl", "--user", "is-active", "--quiet", "cvw-step53-g-matrix-01"],
            check=False,
        )
        if service.returncode:
            break
        for process in Path("/proc").glob("[0-9]*"):
            try:
                if process.stat().st_uid != run.stat().st_uid:
                    continue
                args = process.joinpath("cmdline").read_bytes().rstrip(b"\0").split(b"\0")
                if len(args) != 11 or args[3] != b"worker" or args[6] != b"open":
                    continue
                if not Path(args[2].decode()).name == "run-p3.py":
                    continue
                trial = Path(args[8].decode()).resolve().relative_to(run)
                cg = process.joinpath("cgroup").read_text().strip().split(":", 2)[-1]
                unit = Path(cg).name
                if not unit.startswith("run-") or not unit.endswith(".service"):
                    continue
                base = Path("/sys/fs/cgroup") / cg.lstrip("/")
                stat = counts(base / "memory.stat")
                memory = counts(base / "memory.events")
                pids = counts(base / "pids.events")
                cpu = counts(base / "cpu.stat")
                row = dict(
                    wall_ns=time.time_ns(), trial=str(trial), pid=process.name,
                    memory_current=(base / "memory.current").read_text().strip(),
                    memory_peak=(base / "memory.peak").read_text().strip(),
                    memory_max_events=memory["max"], oom=memory["oom"],
                    oom_kill=memory["oom_kill"], pids_max_events=pids["max"],
                    pids_current=(base / "pids.current").read_text().strip(),
                    cpu_usage_usec=cpu["usage_usec"],
                    **{key: stat[key] for key in fields[5:12]},
                )
            except (OSError, ValueError, IndexError, KeyError):
                continue
            w.writerow(row)
            output.flush()
            if any(int(row[k]) for k in ("memory_max_events", "oom", "oom_kill", "pids_max_events")):
                subprocess.run(["systemctl", "--user", "stop", unit], check=False)
        time.sleep(2)
