#!/usr/bin/env python3
import csv
import hashlib
import json
from pathlib import Path
import re
import statistics
import subprocess

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[2]
RAW = BASE / "raw_logs"
VM = ROOT / "chainmaker/chainmaker-vm-wasmer/vm-wasmer/v2@v2.4.0"


def write_csv(name, fields, rows):
    with (BASE / name).open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def percentile(values, fraction):
    if not values:
        return 0.0
    values = sorted(values)
    return values[round((len(values) - 1) * fraction)]


methods = []
with (BASE / "METHOD_MATRIX.csv").open() as handle:
    for row in csv.DictReader(handle):
        methods.append((int(row["ordinal"]), row["contract"], row["method"]))

runs = {}
all_outcomes = []
for path in RAW.glob("vm-formal-*/outcome.json"):
    data = json.loads(path.read_text())
    all_outcomes.append(data)
    runs[(data["contract"], data["method"], data["mode"], str(data["batch"]))] = data

unsupported = {
    ("bigInput", "ioHeavy"): "INVALID_BUSINESS_RESULT: expected 100; observed empty result and gas=0",
    ("erc721", "accountTokens"): "UNSUPPORTED_BY_CURRENT_TESTINVOKE: Code=1 after legal mint setup",
    ("erc721", "approve"): "UNSUPPORTED_BY_CURRENT_TESTINVOKE: empty synthetic sender cannot authorize approve",
    ("exchange", "buyNow"): "VM_INVOKE_CROSS_CONTRACT_INCOMPLETE",
    ("identity", "address"): "UNSUPPORTED_BY_CURRENT_TESTINVOKE: empty synthetic sender",
    ("identity", "alterAdminAddress"): "UNSUPPORTED_BY_CURRENT_TESTINVOKE: empty synthetic sender/admin",
    ("identity", "callerAddress"): "VM_INVOKE_CROSS_CONTRACT_INCOMPLETE",
    ("itinerary", "queryHistory"): "UNSUPPORTED_BY_CURRENT_TESTINVOKE: Guest returns Code=1",
    ("itinerary", "saveAndQueryHistory"): "UNSUPPORTED_BY_CURRENT_TESTINVOKE: Guest returns Code=1",
    ("raffle", "raffle"): "INVALID_BUSINESS_RESULT: 97/100 empty results despite ContractResult.Code=0",
}

# Batch 1 fact.findByFileHash BASE-F contains a negative UnixNano duration after
# a host clock step. Retain it, exclude the paired batch, and use supplemental b4.
selected_batches = {((contract, method), mode): ["1", "2", "3"]
                    for _, contract, method in methods for mode in ("BASE-R", "BASE-F")}
selected_batches[(("fact", "findByFileHash"), "BASE-F")] = ["2", "3", "4"]
selected_batches[(("compute", "normalCal"), "BASE-F")] = ["2", "3", "4"]

batch_rows = []
pool_rows = []
resource_rows = []
shutdown_rows = []
for data in sorted(all_outcomes, key=lambda d: (d["contract"], d["method"], d["mode"], str(d["batch"]))):
    summary = data.get("summary") or {}
    inv = data.get("invocations") or []
    valid_timing = bool(inv) and all(x["execution_time_s"] > 0 for x in inv if x["contract_code"] == 0)
    selected = str(data["batch"]) in selected_batches.get(((data["contract"], data["method"]), data["mode"]), [])
    batch_rows.append({
        "contract": data["contract"], "method": data["method"], "mode": data["mode"],
        "batch": data["batch"], "selected": selected, "valid_timing": valid_timing,
        "attempted": summary.get("attempted", 0), "success": summary.get("success", 0),
        "failed": summary.get("failed", 0), "sum_execution_time_s": summary.get("sum_execution_time_s", ""),
        "vm_invoke_tps": summary.get("vm_invoke_tps", ""), "invoke_mean_s": summary.get("invoke_mean_s", ""),
        "invoke_p50_s": summary.get("invoke_p50_s", ""), "invoke_p95_s": summary.get("invoke_p95_s", ""),
    })
    text = (RAW / data["label"] / "console.log").read_text(errors="replace")
    ids = re.findall(r"ORIGINAL_POOL_TRACE event=get(?:_waited)? instance_id=([0-9a-f]+)", text)
    repeated = len(ids) - len(set(ids))
    pool_rows.append({
        "label": data["label"], "contract": data["contract"], "method": data["method"],
        "mode": data["mode"], "batch": data["batch"], "get": summary.get("pool_get", ""),
        "revert": summary.get("pool_revert", ""), "reuse_return": summary.get("pool_reuse_return", ""),
        "discard_return": summary.get("pool_discard_return", ""), "create_count": summary.get("pool_create", ""),
        "inventory_preclose": summary.get("pool_inventory", ""), "current_size_preclose": summary.get("pool_current_size", ""),
        "get_uuid_count": len(ids), "unique_get_uuid_count": len(set(ids)), "repeated_get_uuid_count": repeated,
    })
    resource_rows.append({
        "label": data["label"], "contract": data["contract"], "method": data["method"],
        "mode": data["mode"], "batch": data["batch"], "process_wall_s": data["wall_s"],
        "rss_peak_mib": data["rss_peak_mib"], "threads_peak": data["threads_peak"],
        "pids_gone": data["pids_gone"], "limit_reason": data["reason"],
    })
    preclose = summary.get("pool_current_size") == summary.get("pool_inventory")
    shutdown_rows.append({
        "label": data["label"], "mode": data["mode"], "process_exit": "PASS" if data["shutdown_status"] == "PASS" else "FAIL",
        "pids_gone": data["pids_gone"], "pool_close_waited": False,
        "preclose_inventory_consistent": preclose,
        "shutdown_status": "UNVERIFIED_ASYNC_CLOSE" if data["shutdown_status"] == "PASS" else "FAIL",
        "note": "vmPool.close only closes closeC and does not wait for refresh-loop drain",
    })

result_rows = []
correctness_rows = []
aggregate = {}
for ordinal, contract, method in methods:
    key = (contract, method)
    if key in unsupported:
        for mode in ("BASE-R", "BASE-F"):
            result_rows.append({"ordinal": ordinal, "contract": contract, "method": method, "mode": mode,
                                "status": unsupported[key], "batches": 0, "attempted": 0, "success": 0,
                                "failed": 0, "sum_execution_time_s": "", "vm_invoke_tps": "",
                                "invoke_mean_ms": "", "invoke_p50_ms": "", "invoke_p95_ms": ""})
        correctness_rows.append({"ordinal": ordinal, "contract": contract, "method": method,
                                 "status": unsupported[key], "result_sha_match": "N/A", "gas_match": "N/A",
                                 "rwset_count_match": "N/A", "event_count_match": "N/A", "all_calls_success": False})
        continue
    paired = []
    all_success = True
    for mode in ("BASE-R", "BASE-F"):
        batches = selected_batches[(key, mode)]
        chosen = [runs[(contract, method, mode, batch)] for batch in batches]
        invocations = [x for run in chosen for x in run["invocations"]]
        successes = [x for x in invocations if x["contract_code"] == 0]
        times = [x["execution_time_s"] for x in successes]
        timing_ok = len(successes) == 300 and all(value > 0 for value in times)
        status = "PASS" if timing_ok else "INVALID_TIMING_OR_FAILURE"
        total = sum(times) if timing_ok else 0
        tps = len(successes) / total if total > 0 else 0
        aggregate[(key, mode)] = {"tps": tps, "p50": percentile(times, .50) * 1000,
                                  "p95": percentile(times, .95) * 1000, "status": status}
        result_rows.append({
            "ordinal": ordinal, "contract": contract, "method": method, "mode": mode, "status": status,
            "batches": len(chosen), "attempted": len(invocations), "success": len(successes),
            "failed": len(invocations) - len(successes), "sum_execution_time_s": f"{total:.9f}" if timing_ok else "",
            "vm_invoke_tps": f"{tps:.3f}" if timing_ok else "", "invoke_mean_ms": f"{statistics.mean(times)*1000:.6f}" if timing_ok else "",
            "invoke_p50_ms": f"{percentile(times,.50)*1000:.6f}" if timing_ok else "",
            "invoke_p95_ms": f"{percentile(times,.95)*1000:.6f}" if timing_ok else "",
        })
        paired.append(invocations)
        all_success &= len(successes) == 300
    compare = lambda field: all(a[field] == b[field] for a, b in zip(paired[0], paired[1]))
    correctness_rows.append({
        "ordinal": ordinal, "contract": contract, "method": method, "status": "MEASURED",
        "result_sha_match": compare("result_sha256"), "gas_match": compare("gas_used"),
        "rwset_count_match": all((a["rwset_reads"], a["rwset_writes"]) == (b["rwset_reads"], b["rwset_writes"]) for a,b in zip(*paired)),
        "event_count_match": compare("events"), "all_calls_success": all_success,
    })

write_csv("VM_INVOKE_BATCH_RESULTS.csv", list(batch_rows[0]), batch_rows)
write_csv("VM_INVOKE_RESULTS.csv", list(result_rows[0]), result_rows)
write_csv("CORRECTNESS.csv", list(correctness_rows[0]), correctness_rows)
write_csv("POOL_TRACE.csv", list(pool_rows[0]), pool_rows)
write_csv("RESOURCE_TRACE.csv", list(resource_rows[0]), resource_rows)
write_csv("SHUTDOWN_STATUS.csv", list(shutdown_rows[0]), shutdown_rows)

node_rows = [{"ordinal": o, "contract": c, "method": m, "reuse_vm_log_tps": "", "fresh_vm_log_tps": "",
              "status": "NOT_RUN_MISSING_OPERATION_GUIDE_AND_NODE_SOURCE_IDENTITY", "success_send_count": "N/A",
              "vm_log_count": "N/A", "global_vm_wall_ns": "N/A"} for o,c,m in methods]
write_csv("NODE_VM_LOG_RESULTS.csv", list(node_rows[0]), node_rows)

matrix_rows = []
for o,c,m in methods:
    status = unsupported.get((c,m), "MEASURED_3X100_EACH_MODE")
    matrix_rows.append({"ordinal": o, "contract": c, "method": m, "vm_testinvoke_status": status,
                        "node_status": "NOT_RUN_MISSING_OPERATION_GUIDE_AND_NODE_SOURCE_IDENTITY"})
write_csv("METHOD_MATRIX.csv", list(matrix_rows[0]), matrix_rows)

guest_rows = []
toolkit = Path("/home/frankie/mygitprojects/chainmaker-test-toolkit-master/chainmaker-performance-test/contract/claim_demo")
for contract in sorted({c for _,c,_ in methods}):
    current = VM / "testdata" / f"{contract}-go.wasm"
    wang = toolkit / f"{contract}-go.wasm"
    ch = hashlib.sha256(current.read_bytes()).hexdigest()
    wh = hashlib.sha256(wang.read_bytes()).hexdigest() if wang.exists() else "MISSING"
    guest_rows.append({"contract": contract, "runtime": "WASMER", "current_path": str(current),
                       "current_sha256": ch, "wang_bench_path": str(wang), "wang_bench_sha256": wh,
                       "byte_identical": ch == wh, "build_source": "unknown"})
write_csv("GUEST_MANIFEST.csv", list(guest_rows[0]), guest_rows)

head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
binary = BASE / "binaries/cvw-baseline-v1.test"
native = VM / "wasmer-go/packaged/lib/linux-amd64/libwasmer.so"
manifest = {
    "baseline": "CVW unified performance baseline V1", "branch_head_before_report_commit": head,
    "base_cvw": "c3e8f2cc1479a11450d61e342a93c3b2416b7cff", "reuse_parent": "c845afa369738b6c2234109f4acab7fbdf5a3934",
    "binary_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
    "native_sha256": hashlib.sha256(native.read_bytes()).hexdigest(), "vm_formal_processes": len(all_outcomes),
    "vm_primary_methods": 27, "vm_unsupported_methods": 10, "node_stage": "NOT_RUN",
    "node_blockers": ["压测操作说明(1).md not found", "chainmaker-go is dirty and resolves vm-wasmer to main CVW rather than this baseline worktree", "const_config.yml currently has loop_num=10, not standard 100"],
    "clock_incident": "fact.findByFileHash BASE-F batch1 invocation99=-0.631912208s and compute.normalCal BASE-F batch1 invocation50=-0.647816598s after host clock steps; raw retained; paired batch4 runs added",
}
(BASE / "RUN_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")

(BASE / "BASELINE_IDENTITY.md").write_text(f"""# Baseline identity

- Base CVW: `c3e8f2cc1479a11450d61e342a93c3b2416b7cff`
- Reuse experiment parent: `c845afa369738b6c2234109f4acab7fbdf5a3934`
- Report-time source HEAD: `{head}`
- Binary SHA-256: `{manifest['binary_sha256']}`
- Native Wasmer SHA-256: `{manifest['native_sha256']}`
- BASE-R/BASE-F use the same binary. `CM_WASMER_FORCE_NO_REUSE` is the sole mode input.
- The current eight Guest files and toolkit Guest files are recorded separately in `GUEST_MANIFEST.csv`; no Guest was rebuilt or replaced.
""")

table_a = []
for o,c,m in methods:
    key=(c,m); r=aggregate.get((key,"BASE-R")); f=aggregate.get((key,"BASE-F")); corr=correctness_rows[o-1]
    if r and f:
        row=f"| {c}.{m} | {r['tps']:.1f} | {f['tps']:.1f} | {r['p50']:.3f} | {f['p50']:.3f} | {corr['gas_match']} | PASS | PASS | async close未等待 |"
    else:
        row=f"| {c}.{m} | N/A | N/A | N/A | N/A | N/A | N/A | N/A | {unsupported[key]} |"
    table_a.append(row)
table_b=[f"| {c}.{m} | N/A | N/A | N/A | N/A | N/A | N/A | NOT RUN |" for _,c,m in methods]
references = {
    ("compute","bigNumCal"):295.8, ("compute","hashCal"):769.6, ("compute","normalCal"):408.7,
    ("erc721","mint"):4077.5, ("erc721","setApprovalForAll2"):1590.1, ("erc721","transferFrom"):1590.8,
    ("exchange","buyNow"):881.2, ("fact","saveAndFindByFileHash"):2959.1,
    ("identity","addWriteList"):1346.1, ("identity","isApprovedUser"):1410.3,
    ("raffle","registRaffle"):3069.1, ("itinerary","saveAndQueryHistory"):2077.0,
}
history_rows=[]
for key, reference in references.items():
    measured=aggregate.get((key,"BASE-R"))
    value=measured["tps"] if measured else None
    delta=(value/reference-1)*100 if value is not None else None
    history_rows.append({"contract":key[0],"method":key[1],"wang_reference_tps":reference,
                         "base_r_vm_invoke_tps":f"{value:.3f}" if value is not None else "N/A",
                         "relative_delta_percent":f"{delta:.2f}" if delta is not None else "N/A",
                         "within_10_percent":abs(delta)<=10 if delta is not None else "N/A"})
write_csv("HISTORICAL_12_COMPARISON.csv", list(history_rows[0]), history_rows)
history_text="## 王浅秋12方法sanity check\n\n| 方法 | 参考TPS | BASE-R VM Invoke TPS | 差异 | ±10%内 |\n|---|---:|---:|---:|---|\n"+"\n".join(
    f"| {r['contract']}.{r['method']} | {r['wang_reference_tps']:.1f} | {r['base_r_vm_invoke_tps']} | {r['relative_delta_percent'] + '%' if r['relative_delta_percent'] != 'N/A' else 'N/A'} | {r['within_10_percent']} |" for r in history_rows)
(BASE / "README.md").write_text("""# CVW 37-method Original Pool baseline V1

## 表A：VM Invoke

| 方法 | Reuse TPS | Fresh TPS | Reuse P50 ms | Fresh P50 ms | Gas一致 | Reuse真实性 | Fresh真实性 | 退出状态 |
|---|---:|---:|---:|---:|---|---|---|---|
"""+"\n".join(table_a)+"""

TPS严格为 `successCnt / sum(InvokeTime executionTime)`。29个方法完成每模式3个独立进程、每进程100次；其中27个形成主TPS，`bigInput.ioHeavy` 与 `raffle.raffle` 因业务结果不正确降级为N/A。另有8个方法在预检阶段即无法由当前TestInvoke构造可信业务状态。BASE-R日志存在相同Instance UUID反复Get/Revert；BASE-F所有正式运行均为reuse_return=0且执行后进入discard分支。

`fact.findByFileHash` 与 `compute.normalCal` 的 Fresh batch1 各发生一次宿主时钟回拨，产生负executionTime；原样保留并新增batch4。Reuse主汇总使用原batch1/2/3，Fresh使用batch2/3/4。`normalCal` Reuse batch4又观测到一次回拨，作为异常证据保留但不进入主表。

## 表B：4-node VM-log

| 方法 | Reuse VM-log TPS | Fresh VM-log TPS | 相对差异 | 成功发送数 | VM日志数 | Gas/业务状态 | 节点退出状态 |
|---|---:|---:|---:|---:|---:|---|---|
"""+"\n".join(table_b)+"""

"""+history_text+"""

四节点阶段未运行。工作区缺少指定的 `压测操作说明(1).md`；现有 `chainmaker-go` 工作区含用户未提交修改，并且 go.mod 指向主 `CVW` 而非本基线worktree；现有 `const_config.yml` 还是loop_num=10。为避免覆盖用户修改、运行错误源码身份或擅自编造协议，本轮没有启动/重置集群。

## 主要观察

- `normalCal` 是Guest计算主导场景，Reuse/Fresh接近；许多短方法的Reuse远快于Forced Fresh。
- 多个写方法在Reuse与Fresh之间出现Gas不一致，详见 `CORRECTNESS.csv`。这是真实观察，不被改写或删除。
- BASE-F进程都退出且PID消失，但原 `vmPool.close()` 只发送close信号、不等待refresh loop排空。正式运行不能证明池已正常排空，Fresh若干样本在close前还出现`current_size != inventory`。
- `buyNow` 在VM TestInvoke层为 `VM_INVOKE_CROSS_CONTRACT_INCOMPLETE`，没有用Factory Harness数字替代。
- 王浅秋12方法值仅作sanity check；由于10个方法N/A、Guest身份差异见manifest且四节点未运行，本结果不能宣称完整复现历史表。
""")
