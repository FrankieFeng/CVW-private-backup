"""Reuse Step51 vm_case and the Step52E semantic gate for the G matrix."""
import argparse
from collections import Counter
import csv
import fcntl
import hashlib
import importlib.util
import inspect
import json
from math import ceil
import os
from pathlib import Path
import platform
import re
import resource
import subprocess
import sys
import time

root = Path(__file__).resolve().parents[1]
arena = Path.home() / "cvw-step51-revalidation-01/unified/payload-arena"
native = (arena / "native/libwasmer.so").resolve()
followup = root.parent
base = Path.home() / "cvw-step53-followups-20261202"
methods = ("erc721.ownerOf", *(f"bigInput.inputSize@{s}" for s in (4096,65536,524288,786432)))
fields = ("status","reason","committed","tps","wall_tps","p50_ms","p95_ms","p99_ms",
          "e2e_p50_ms","e2e_p95_ms","e2e_p99_ms","get_p50_us","get_p95_us","get_p99_us",
          "acquire_us","start_us","marshal_us","allocate_us","move_us","close_us",
          "gas_values","peak_rss_kib","cpu_user_s","cpu_sys_s","peak_threads","peak_fd",
          "created","consumed","closed","discarded","raw_path")

def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def load(path):
    sys.path.insert(0,str(path.parent))
    spec=importlib.util.spec_from_file_location("g_adapted",path)
    m=importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(m)
    finally:
        sys.path.pop(0)
    return m

def write(path,data):
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")

def records(path, tag):
    with path.open(errors="replace") as stream:
        for line in stream:
            if tag in line:
                yield json.JSONDecoder().raw_decode(line.split(tag,1)[1])[0]

def quantile(seq, q):
    return sorted(seq)[ceil(q*len(seq))-1]

def cgroup_snapshot():
    cg=next(line.split("::",1)[1] for line in Path("/proc/self/cgroup").read_text().splitlines() if line.startswith("0::"))
    p=Path("/sys/fs/cgroup")/cg.lstrip("/")
    names=("memory.max","memory.swap.max","memory.peak","memory.events","pids.max","pids.events","cpu.stat")
    return {name:(p/name).read_text() for name in names}

def audit(path,group):
    log=path/"raw.log"
    links={}
    created,closed,discarded=Counter(),Counter(),Counter()
    for l in log.open(errors="replace"):
        if "STEP51_INSTANCE " in l:
            match=re.search(r"STEP51_INSTANCE tx=(\S+) id=(\S+) reuse=false create_fresh=true",l)
            assert match, l
            tx,i=match.groups()
            assert tx not in links,tx
            links[tx]=i
        for token, bucket in (("new instance id: ",created),("CallDeallocate site=CloseInstance instance_id=",closed),
                              ("STEP53_G_DISCARD id=",discarded)):
            if token in l:
                i=l.split(token,1)[1].strip().split()[0]
                if re.fullmatch(r"[0-9a-f]{32}",i): bucket[i]+=1
        if "STEP53_INVENTORY_FAILURE " in l:
            raise AssertionError(l.strip())
    targets={r["tx_id"] for r in records(log,"BENCH_RECEIPT ")}
    assert targets<=links.keys()
    assert len(links)==len(set(links.values()))
    assert all(c==1 for counter in (created,closed,discarded) for c in counter.values())
    assert not set(closed)&set(discarded)
    assert set(created)==set(closed)|set(discarded)
    assert set(links.values())<=set(closed)
    # One verifier and the original Pool's five resident instances.
    without_tx=set(closed)-set(links.values())
    assert len(without_tx)==6, f"unexpected legacy/verifier count {len(without_tx)}"
    out=dict(created=len(created),consumed=len(links),closed=len(closed),discarded=len(discarded),
             target_uuids=len(targets),pool_verification=1, legacy_pool_drained=5)
    if group in ("G1","G3"):
        with log.open() as stream:
            row,=[l for l in stream if l.startswith("STEP53_INVENTORY ")]
        inv=dict((k,int(v)) for k,v in re.findall(r"(\w+)=(\d+)",row))
        assert inv["cap"]==4 and inv["depth"]==0
        assert inv["produced"]==len(created)-6==inv["closed"]+inv["discarded"]
        assert inv["consumed"]==inv["closed"]==len(links) and inv["discarded"]==len(discarded)
        write(path/"inventory-audit.json",inv)
        waits,=records(log,"STEP53_INV_WAIT_VALUES ")
        assert len(waits)==len(links)
        # Single consumer, including in both offer modes. The logs and waits preserve its order.
        selected=[w for tx,w in zip(links,waits) if tx in targets]
        out.update({f"get_p{p}_us":quantile(selected,p/100)/1000 for p in (50,95,99)})
    else:
        assert not discarded
    write(path/"lifecycle.json",out)
    return out

def worker(group,method,phase,batch,path,rate,seconds):
    adapter_path=arena/"adapters/run_series.py"
    os.environ["STEP51_VARIANT"]="F4"
    a=load(adapter_path)
    fixture=a.fixture
    name,_,size=method.partition("@")
    key=f"step53-g/{os.environ.get('STEP53_G_RUN','pilot')}/{phase}/{method}/{batch}"
    def plan(which,n):
        p=fixture(which,n)
        if phase=="reference":
            p=fixture(which,1)
            from copy import deepcopy
            p["targets"]=[dict(deepcopy(p["targets"][0]),index=i) for i in range(n)]
        if size and int(size)!=524288:
            sample="0123456789abcdefABCDEFGHIJKLMNOPQRSTUVWXYZ"
            inp=(sample*((int(size)+len(sample)-1)//len(sample)))[:int(size)]
            for row in p["targets"]:row["params"]["data"]=inp
            p["expected"]=str(len(inp))
        for i,row in enumerate(p["targets"]):
            row["tx_id"]=hashlib.sha256(f"{key}/{i}".encode()).hexdigest()
        return p
    a.fixture=plan
    fixed_plan=plan(name,1)
    label,=fixed_plan["initial_contracts"]
    names={"erc721":"4f983fd2e0068fcd06cadb60b084dfe8d3214811d4a36e85248046f182347f82",
           "bigInput":"3eb38ef3f8d05d85408c19ef1f7758f6eeaa4a3fc9eb2af07fae8d6921dc7a95"}
    assert sha(arena/f"guest/{label}.wasm")==names[label]
    assert sha(native)=="63a8cc8072503cff8ab469b4f8d3a7fa6a207e3d658d5bdf33a74c420341b50c"
    elf=root/f"build/{group}.test"
    expected = {Path(f).name:h for h,f in map(str.split,(root/"raw/build/ELF_SHA256SUMS").read_text().splitlines())}
    assert sha(elf)==expected[elf.name]
    payload=path/"payload"
    (payload/"bin").mkdir(parents=True)
    (payload/"bin/vm-test").symlink_to(elf)
    (payload/"guest").symlink_to(arena/"guest")
    a.PACK,a.NATIVE=payload,native
    config=dict(LD_LIBRARY_PATH=str(native.parent),GOMAXPROCS="2",CM_WASMER_FORCE_NO_REUSE="1",
                CM_CVW_COPY="1",CM_CVW_COW="1",CHAINMAKER_WASMER_PROCESS_ISOLATION="0",
                CM_CVW_STEP51_PROPOSER_REUSE="0",CM_CVW_STEP51_TRACE="1",CM_WASMER_CLOSE_DRAIN_TRIM="1",
                CM_STEP53_INVENTORY_CAP="4",STEP53_G_GROUP=group,STEP53_G_BATCH=key,
                STEP53_G_RATE=str(rate),STEP53_G_SECONDS=str(seconds))
    a.ENV.update(config)
    parameter=fixed_plan["targets"][0]["params"].get("data","").encode()
    if size:assert len(parameter)==int(size)
    write(path/"identity.json",dict(group=group,elf_sha=sha(elf),native_sha=sha(native),guest_sha=names[label],
            params_bytes=len(parameter),params_sha=hashlib.sha256(parameter).hexdigest(),
            adapter_sha=sha(adapter_path),fixture_sha=sha(arena/"adapters/fixture.py"),env=config))
    sampler=a.procrss
    fd,threads=[],[]
    prev_sample=[0.0]
    thermals=list(Path("/sys/class/thermal").glob("thermal_zone*/temp"))
    freqs=list(Path("/sys/devices/system/cpu").glob("cpu[0-9]*/cpufreq/scaling_cur_freq"))
    freqs=[file for file in freqs if int(file.parents[1].name[3:])<16]
    def measurement(pid):
        vals=sampler(pid)
        threads.append(vals.get("Threads",0))
        try:
            count=len(os.listdir(f"/proc/{pid}/fd"))
            fd.append(count)
            a.append(path/"fd-samples.csv",("time","pid","open_fds"),dict(time=a.iso(),pid=pid,open_fds=count))
        except (FileNotFoundError,ProcessLookupError,PermissionError) as e:
            a.append(path/"fd-skips.csv",("time","pid","reason"),dict(time=a.iso(),pid=pid,reason=type(e).__name__))
        if time.monotonic()-prev_sample[0]>=1:
            def read(files):
                out={}
                for f in files:
                    try:out[str(f)]=f.read_text().strip()
                    except OSError:pass
                return out
            with (path/"host-samples.jsonl").open("a") as log:
                log.write(json.dumps(dict(time=a.iso(),freq_khz=read(freqs),temperature_mC=read(thermals),
                                          load=Path("/proc/loadavg").read_text().strip()))+"\n")
            prev_sample[0]=time.monotonic()
        return vals
    a.procrss=measurement
    before=cgroup_snapshot()
    assert before["memory.max"].strip()==str(3*1024**3)
    assert before["memory.swap.max"].strip()=="0" and before["pids.max"].strip()=="600"
    assert os.sched_getaffinity(0)==set(range(16))
    if rate or phase=="reference":
        src=inspect.getsource(a.vm_case)
        def exact(old,new):
            nonlocal src
            assert src.count(old)==1,old
            src=src.replace(old,new)
        exact("n=10 if phase=='smoke' else 100","n=1" if rate else "n=10")
        if rate:
            exact("'-test.timeout=110s'", f"'-test.timeout={seconds+35}s'")
            exact("start>120",f"start>{seconds+45}")
            exact("    if not reason and (p.returncode or len(receipts)!=n):",
                  '''    offers=list(g_records(d/'raw.log','STEP53_G_OFFER '))
    n=offers[0]["submitted"] if len(offers)==1 else -1
    if not reason and (p.returncode or len(receipts)!=n or n<=0):''')
        (path/"adapter-overlay.py").write_text(src)
        a.g_records=records
        exec(compile(src,str(adapter_path),"exec"),vars(a))
    try:
        result=a.vm_case(argparse.Namespace(vm_gib=3,floor_gib=20),path,name,phase,"proposer")
    finally:
        after=cgroup_snapshot()
        write(path/"cgroup.json",dict(before=before,after=after))
    res=resource.getrusage(resource.RUSAGE_CHILDREN)
    result.update(cpu_user_s=res.ru_utime,cpu_sys_s=res.ru_stime,peak_threads=max(threads,default=0),
                  peak_fd=max(fd,default=None),raw_path=str(path))
    try:
        for file,keys in (("memory.events",("max","oom","oom_kill")),("pids.events",("max",))):
            old,new=[dict(line.split() for line in snap[file].splitlines()) for snap in (before,after)]
            assert not any(old.get(k,"0")!=new.get(k,"0") for k in keys),file
        if result["status"]=="PASS":
            config_witness,=records(path/"raw.log","STEP53_G_GROUP ")
            assert config_witness==dict(group=group,bulk=group in ("G2","G3"))
            result.update(audit(path,group))
            timing=list(records(path/"raw.log","STEP53_G_REQUEST "))
            window,=records(path/"raw.log","STEP51_WINDOW ")
            assert len(timing)==window["targets"]==result["committed"]
            result["wall_tps"]=window["targets"]*1e9/window["duration_ns"]
            with (path/"receipts.jsonl").open() as f:
                invoke=[json.loads(l)["invoke_ns"] for l in f]
            for q in (50,95,99):
                if q==99:result[f"p{q}_ms"]=quantile(invoke,q/100)/1e6
                result[f"e2e_p{q}_ms"]=quantile([v["e2e_ns"] for v in timing],q/100)/1e6
            for k in ("acquire","start","marshal","allocate","move","close"):
                result[f"{k}_us"]=sum(v[f"{k}_ns"] for v in timing)/len(timing)/1000
            if rate:
                offer,=records(path/"raw.log","STEP53_G_OFFER ")
                assert offer["offered"]==rate*seconds==offer["submitted"]+offer["dropped"]
                assert offer["submitted"]==offer["completed"]==result["committed"]
                supplied=list(records(path/"raw.log","STEP53_G_SUPPLY "))
                write(path/"supply.json",supplied)
                write(path/"offer.json",offer)
                waits=[v["request_acquire_ns"] for v in timing]
                write(path/"open-latency.json",dict((f"acquire_p{q}_ms",quantile(waits,q/100)/1e6) for q in (50,95,99)))
    except (AssertionError,ValueError,KeyError) as exc:
        result.update(status="FAIL",reason=f"audit: {exc}")
    write(path/"result.json",result)

def run_one(group,method,phase,batch,path,rate=0,seconds=0):
    path.mkdir(parents=True)
    cmd=["systemd-run","--user","--quiet","--wait","--pipe","--collect",f"--setenv=STEP53_G_RUN={os.environ.get('STEP53_G_RUN','g')}","-p","MemoryMax=3G",
         "-p","MemorySwapMax=0","-p","TasksMax=600","-p","CPUAffinity=0-15","-p",
         f"RuntimeMaxSec={seconds+90 if rate else 140}","-p","OOMPolicy=kill",
         sys.executable,"-B",str(Path(__file__).resolve()),"worker",group,method,phase,str(batch),str(path),
         str(rate),str(seconds)]
    write(path/"supervisor.json",cmd)
    with (path/"supervisor.log").open("w") as f:
        rc=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT).returncode
    if rc or not (path/"result.json").exists():
        return dict(status="FAILED",reason=f"isolated worker exit {rc}",raw_path=str(path))
    row=json.loads((path/"result.json").read_text())
    if row["status"]!="PASS":row["status"]="FAILED"
    return row

def groups(method):
    return ("G0","G1") if method.startswith("erc721") else ("G0","G1","G2","G3")

def short(run):
    gate=load(base/"step-52e-f3-regression/run.py").semantic
    os.environ["STEP53_G_RUN"]=run.name
    run.mkdir()
    with (run/"environment.txt").open("w") as f:
        for cmd in (["date","-Is"],["uname","-a"],["lscpu"],["free","-h"],["df","-h","."],["uptime"]):
            subprocess.run(cmd,stdout=f,check=True)
    columns=("method","phase","batch","group",*fields)
    allowed={}
    with (run/"batches.csv").open("w",newline="") as f:
        out=csv.DictWriter(f,columns,extrasaction="ignore")
        out.writeheader()
        for phase,batch in [("smoke",0),*(("formal",b) for b in range(1,6))]:
            # Rotate group order within a paired block and reverse the method
            # traversal on even formal batches.
            order=methods if batch%2 else methods[::-1]
            for m in order:
                selected=groups(m)
                k=(batch-1)%len(selected) if batch else 0
                turns=selected[k:]+selected[:k]
                results={}
                for g in turns:
                    path=run/phase/str(batch)/m/g
                    if phase=="formal" and g not in allowed[m]:
                        results[g]=dict(status="NOT_RUN",reason="smoke or earlier same-method gate failed")
                    else:
                        results[g]=run_one(g,m,phase,batch,path)
                ref=results["G0"]
                expected=10 if phase=="smoke" else 100
                a=gate(ref["raw_path"]) if ref["status"]=="PASS" else None
                valid=set()
                for g in selected:
                    row=results[g]
                    if row["status"]=="PASS":
                        b=gate(row["raw_path"])
                        differences=sorted(b.keys()^a.keys() | {tx for tx in a.keys()&b.keys() if a[tx]!=b[tx]}) if a is not None else None
                        write(Path(row["raw_path"])/"parity.json",dict(compared=len(b) if a is not None else 0,different_txids=differences))
                        if a is not None and not differences and len(b)==expected:
                            row["status"]="VERIFIED"
                            valid.add(g)
                        else:
                            row.update(status="FAILED",reason="semantic parity or same-block reference missing")
                    out.writerow(dict(method=m,phase=phase,batch=batch,group=g,**row))
                    f.flush()
                    print(phase,batch,m,g,row["status"],row.get("reason",""),flush=True)
                allowed[m]=valid if phase=="smoke" else allowed[m]&valid

def normalize_repeated(row):
    row=json.loads(json.dumps(row))
    for k in ("tx_id","index","invoke_ns"):row.pop(k,None)
    row["block_context"].pop("position",None)
    for call in row["calls"]:
        call.pop("tx_id",None)
        call.pop("invoke_ns",None)
    row["rwset"].pop("tx_id",None)
    for k in ("tx_reads","tx_writes"):
        if k in row["rwset"]:row["rwset"][k].sort(key=lambda r:json.dumps(r,sort_keys=True))
    return row

def long_load(run,short_run,quick=False):
    os.environ["STEP53_G_RUN"]=run.name
    run.mkdir()
    by_group={}
    with (short_run/"batches.csv").open() as f:
        for r in csv.DictReader(f):
            if r["status"]=="VERIFIED" and r["phase"]=="formal":
                by_group.setdefault((r["method"],r["group"]),[]).append(r)
    # Use the first target of the admitted same-Guest G0 receipt as semantic control.
    table=run/"trials.csv"
    cols=("method","group","trial","rate","seconds","status","stable","offered","submitted","completed",
          "dropped","central_completed_per_s","backlog_last20_max","end_depth","empty","first_empty_tick","first_backlog_tick",
          "request_acquire_p50_ms","request_acquire_p95_ms","request_acquire_p99_ms",*fields[2:])
    with table.open("w",newline="") as out_file:
        out=csv.DictWriter(out_file,cols,extrasaction="ignore")
        out.writeheader()
        for m in ("erc721.ownerOf","bigInput.inputSize@524288"):
            for group in ("G1","G3"):
                # ownerOf G3 is supply-only. Require the configuration-specific
                # fixed-state control preview below in addition to G1 formal.
                guard="G1" if m.startswith("erc721") else group
                if len(by_group.get((m,guard),[]))!=5 or len(by_group.get((m,"G0"),[]))!=5:
                    out.writerow(dict(method=m,group=group,status="NOT_RUN",reason="formal prerequisite"))
                    continue
                control_dir=run/m/"control-reference"
                if not control_dir.exists():
                    ref=run_one("G0",m,"reference","fixed",control_dir)
                    if ref["status"]!="PASS":
                        out.writerow(dict(method=m,group=group,status="NOT_RUN",reason="fixed-state reference failed"))
                        continue
                if json.loads((control_dir/"result.json").read_text())["status"]!="PASS":
                    continue
                with (control_dir/"receipts.jsonl").open() as f:
                    want=normalize_repeated(json.loads(next(f)))
                def trial(tag,rate,seconds):
                    path=run/m/group/tag
                    row=run_one(group,m,"open",f"{group}-{tag}",path,rate,seconds)
                    row.update(method=m,group=group,trial=tag,rate=rate,seconds=seconds)
                    if row["status"]=="PASS":
                        count=0
                        with (path/"receipts.jsonl").open() as f:
                            for line in f:
                                if normalize_repeated(json.loads(line))!=want:
                                    row.update(status="FAILED",reason=f"fixed-state ledger/return/Gas parity mismatch #{count}")
                                    break
                                count+=1
                        row["parity_count"]=count
                        write(path/"open-parity.json",dict(compared=count,status=row["status"]))
                    if row["status"]=="PASS":
                        offer=json.loads((path/"offer.json").read_text())
                        supply=json.loads((path/"supply.json").read_text())
                        lat=json.loads((path/"open-latency.json").read_text())
                        ticks={v["tick"]:v for v in supply}
                        assert set(range(seconds+1))<=ticks.keys()
                        window=[ticks[i] for i in range(max(1,seconds-19),seconds+1)]
                        later=ticks[max(1,seconds-2)]
                        earlier=ticks[min(2,seconds-2)]
                        actual=(later["completed"]-earlier["completed"])*1e9/max(1,later["elapsed_ns"]-earlier["elapsed_ns"])
                        backlog=max(v["backlog"] for v in window)
                        resource_ok=row["peak_rss_kib"]<2.4*1024**2
                        first_empty=next((s["tick"] for s in supply[1:] if s["empty"]>supply[0]["empty"]),None)
                        empty=ticks[-1]["empty"]-ticks[0]["empty"]
                        stable=(not offer["dropped"] and backlog<=max(8,int(rate*.02))
                                and actual>=.97*rate and resource_ok and
                                empty<=max(2,rate*seconds*.001))
                        if not resource_ok:
                            row.update(status="FAILED",reason="soft RSS escalation threshold")
                        else:row["status"]="VERIFIED"
                        row.update({k:offer[k] for k in ("offered","submitted","completed","dropped")})
                        row.update(stable=str(stable),central_completed_per_s=actual,backlog_last20_max=backlog,
                                   end_depth=ticks[seconds]["depth"],empty=empty,first_empty_tick=first_empty,
                                   first_backlog_tick=next((s["tick"] for s in supply[1:] if s["backlog"]>=128),None),
                                   **{f"request_{k}":v for k,v in lat.items()})
                    out.writerow(row)
                    out_file.flush()
                    print(m,group,tag,row["status"],row.get("stable"),row.get("central_completed_per_s"),flush=True)
                    return row
                if trial("preview",5,2)["status"]!="VERIFIED":
                    continue
                initial=800 if m.startswith("erc721") else 665
                calibration=trial("calibration",int(initial*1.7),10)
                if calibration["status"]!="VERIFIED":
                    continue
                reference=max(1,round(calibration["central_completed_per_s"]/10)*10)
                if quick:continue
                stable_rate=0
                for factor in (50,75,90,100,110):
                    rate=max(1,round(reference*factor/100))
                    row=trial(f"step-{factor}",rate,60)
                    if row["status"]!="VERIFIED" or row["stable"]!="True":
                        break
                    stable_rate=rate
                if stable_rate:
                    trial("hold",stable_rate,300)

if __name__=="__main__":
    if platform.node().lower()!="wssy-thinkstation-p3-tower" or "microsoft" in platform.release().lower():
        sys.exit("P3 native Linux required")
    if sys.argv[1]=="worker":
        g,m,phase,batch,place,r,s=sys.argv[2:]
        worker(g,m,phase,batch,Path(place),int(r),int(s))
    else:
        with (followup/"followup-control/.p3-run.lock").open("a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            if sys.argv[1]=="short":
                short(root/"raw"/sys.argv[2])
            elif sys.argv[1]=="open":
                long_load(root/"raw"/sys.argv[2],root/"raw"/sys.argv[3],"--quick" in sys.argv[4:])
            else:sys.exit("short RUN or open RUN SHORT_RUN")
