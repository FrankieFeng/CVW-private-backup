"""Derive CSVs and all paired comparisons from admitted G measurements."""
from collections import defaultdict
import csv
import json
from pathlib import Path
from statistics import mean,stdev

root=Path(__file__).resolve().parents[1]
raw=root/"raw"
def rows(path):
    if not path.is_file():return []
    with path.open(newline="") as f:return list(csv.DictReader(f))
def dumps(name, r, fields=None):
    if fields is None:
        fields=list(dict.fromkeys(k for row in r for k in row))
    with (root/name).open("w",newline="") as f:
        w=csv.DictWriter(f,fields,extrasaction="ignore");w.writeheader();w.writerows(r)
def local(path):
    return raw/path.partition("/raw/")[2]

run=raw/"p3-g-short-final"
measure=rows(run/"batches.csv")
supply=rows(raw/"p3-g-open-01/trials.csv")
live=defaultdict(list)
for sample in rows(raw/"p3-g-open-01/live-cgroup.csv"):
    live[sample["trial"]].append(sample)
dumps("PERFORMANCE.csv",measure, list(measure[0]) if measure else ["method","phase","batch","group","status","reason"])
correct=[]
resources=[]
timeline=[]
for row in measure+supply:
    if not row.get("raw_path"):
        continue
    path=local(row["raw_path"])
    def read(name):
        f=path/name
        return json.loads(f.read_text()) if f.exists() else {}
    ident=read("identity.json")
    details=read("result.json")
    samples=live.get("/".join(row[k] for k in ("method","group","trial"))) if row.get("trial") else None
    peak_sample=max(samples,key=lambda s:int(s["memory_current"])) if samples else {}
    if row.get("status") == "FAILED" and not row.get("reason"):
        if int(peak_sample.get("memory_max_events") or 0):
            row["reason"] = "observer stopped the worker after cgroup memory.max events"
        else:
            row["reason"] = details.get("reason", "isolated worker produced no result")
    summary={k:row.get(k,"") for k in ("method","phase","trial","batch","group","status","reason","committed","gas_values","raw_path")}
    summary.update({k:ident.get(k,"") for k in ("elf_sha","native_sha","guest_sha","params_bytes","params_sha")})
    correct.append(dict(summary,**read("parity.json"),**{f"open_{k}":v for k,v in read("open-parity.json").items()},
                        **read("lifecycle.json")))
    cgroup=read("cgroup.json").get("after",{})
    event_counts=dict(l.split() for l in cgroup.get("memory.events","").splitlines())
    process_samples=rows(path/"resources.csv") if not row.get("peak_rss_kib") and not details.get("peak_rss_kib") else []
    if process_samples:
        details["peak_rss_kib"]=max(int(s["rss_kib"]) for s in process_samples)
        details["peak_threads"]=max(int(s["threads"]) for s in process_samples)
        fd_samples=rows(path/"fd-samples.csv")
        if fd_samples:
            details["peak_fd"]=max(int(s["open_fds"]) for s in fd_samples)
    resources.append(dict(
        summary,
        **{k:row.get(k) or details.get(k,"") for k in ("peak_rss_kib","cpu_user_s","cpu_sys_s","peak_threads","peak_fd")},
        cgroup_peak_bytes=cgroup.get("memory.peak","").strip() or peak_sample.get("memory_peak",""),
        cgroup_max_events=event_counts.get("max",peak_sample.get("memory_max_events","")),
        cgroup_oom_kill=event_counts.get("oom_kill",peak_sample.get("oom_kill","")),
        cgroup_anon_at_peak_sample_bytes=peak_sample.get("anon",""),
        cgroup_file_at_peak_sample_bytes=peak_sample.get("file",""),
    ))
    saved=read("supply.json")
    if not saved:
        saved=read("recovered-diagnostic.json").get("supply", [])
    old=None
    for tick in saved:
        extra={}
        if old is not None:
            dt=(tick["elapsed_ns"]-old["elapsed_ns"])/1e9
            if dt>0:
                extra={f"{k}_per_s":(tick[k]-old[k])/dt for k in ("offered","ready","consumed","completed")}
        timeline.append(dict(summary,**tick,**extra))
        old=tick
dumps("SUPPLY_TRIALS.csv",supply, list(dict.fromkeys(k for r in supply for k in r)) if supply else ["method","group","trial","status","stable"])
dumps("CORRECTNESS.csv",correct, list(dict.fromkeys(k for r in correct for k in r)) or ["method","group","status"])
dumps("RESOURCE_METRICS.csv",resources,list(dict.fromkeys(k for r in resources for k in r)) or ["method","group","cpu_user_s","cpu_sys_s","peak_rss_kib","peak_threads","peak_fd"])
dumps("SUPPLY_TIMELINE.csv",timeline,list(dict.fromkeys(k for r in timeline for k in r)) or
      ["method","group","trial","tick","elapsed_ns","offered","ready","consumed","completed","depth","empty","backlog"])
metrics=("tps","wall_tps","p50_ms","p95_ms","p99_ms","e2e_p50_ms","e2e_p95_ms","e2e_p99_ms",
         "acquire_us","start_us","marshal_us","allocate_us","move_us","close_us","cpu_user_s","cpu_sys_s","peak_rss_kib")
valid=defaultdict(dict)
for r in measure:
    if r["status"]=="VERIFIED" and r["phase"]=="formal":
        valid[r["method"],r["group"]][int(r["batch"])]=r
stats=[]
for (m,g), cohort in sorted(valid.items()):
    if len(cohort)!=5:continue
    row=dict(method=m,group=g,batches=len(cohort))
    for metric in metrics:
        a=[float(r[metric]) for r in cohort.values()]
        avg=mean(a)
        sd=stdev(a)
        row.update({f"{metric}_mean":avg,f"{metric}_sd":sd,f"{metric}_cv_pct":100*sd/avg if avg else ""})
    stats.append(row)
dumps("STATISTICS.csv",stats,list(stats[0]) if stats else ["method","group","batches"])
interaction=[]
for m in sorted({m for m,g in valid}):
    groups=("G0","G1") if m=="erc721.ownerOf" else ("G0","G1","G2","G3")
    if any(set(valid[m,g])!=set(range(1,6)) for g in groups):
        continue
    outputs={}
    for field in ("tps","wall_tps"):
        for b in range(1,6):
            values={g:float(valid[m,g][b][field]) for g in groups}
            ratios={"g1_g0":values["G1"]/values["G0"]}
            if "G3" in values:
                a,x,y,z=(values[g] for g in groups)
                ratios.update(g2_g0=y/a,g3_g0=z/a,g3_g1=z/x,g3_g2=z/y,
                              multiplicative_interaction=z*a/(x*y)-1,
                              additive_tps_interaction=z-x-y+a,
                              delay_us_interaction=1e6*(1/z-1/x-1/y+1/a))
            outputs.setdefault(field,[]).append(ratios)
    for field,data in outputs.items():
        interaction.append(dict(method=m,metric=field,**{k:mean(r[k] for r in data) for k in data[0]},
                                **{f"{k}_sd":stdev(r[k] for r in data) for k in data[0]}))
dumps("INTERACTION.csv",interaction,list(dict.fromkeys(k for r in interaction for k in r)) or ["method","metric"])
print("smoke",sum(r["phase"]=="smoke" and r["status"]=="VERIFIED" for r in measure),
      "formal",sum(r["phase"]=="formal" and r["status"]=="VERIFIED" for r in measure),
      "open trials",len(supply),"supply rows",len(timeline))
