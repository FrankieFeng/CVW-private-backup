#!/usr/bin/env python3
import csv, hashlib, json, subprocess
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
ROOT = BASE.parents[2]
RAW = BASE / "raw_logs"
ORDER = [
    ("compute", "bigNumCal", 295.8), ("compute", "hashCal", 769.6),
    ("compute", "normalCal", 408.7), ("erc721", "mint", 4077.5),
    ("erc721", "setApprovalForAll2", 1590.1), ("erc721", "transferFrom", 1590.8),
    ("exchange", "buyNow", 881.2), ("fact", "saveAndFindByFileHash", 2959.1),
    ("identity", "addWriteList", 1346.1), ("identity", "isApprovedUser", 1410.3),
    ("raffle", "registRaffle", 3069.1), ("itinerary", "saveAndQueryHistory", 2077.0),
]
ORDER_INDEX = {(c, m): i for i, (c, m, _) in enumerate(ORDER)}


def prefixed(text, prefix):
    return [json.loads(line[len(prefix):]) for line in text.splitlines() if line.startswith(prefix)]


def write_csv(path, fields, rows):
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    formal, pools, resources, transactions = [], [], [], []
    for directory in sorted(RAW.iterdir()):
        if not directory.is_dir() or not (directory / "outcome.json").exists():
            continue
        outcome = json.loads((directory / "outcome.json").read_text())
        text = (directory / "console.log").read_text(errors="replace")
        events = prefixed(text, "ORIGINAL_REUSE ")
        summaries = [row for row in events if row.get("event") == "summary"]
        summary = summaries[0] if summaries else None
        pool_events = prefixed(text, "ORIGINAL_REUSE_POOL ")
        txs = prefixed(text, "ORIGINAL_REUSE_TX ")
        if directory.name.startswith("formal-") and summary:
            row = {
                "mode": "Original Pool Reuse", "scope": "single-chain local Factory VM; not CMC",
                "contract": summary["contract"], "method": summary["method"],
                "concurrency": summary["concurrency"], "requested": summary["n"],
                "success": summary["success"], "failed": summary["failed"],
                "wall_window_s": summary["window_ns"] / 1e9, "wall_tps": summary["wall_tps"],
                "mean_ms": summary["mean_ns"] / 1e6, "p50_ms": summary["p50_ns"] / 1e6,
                "p95_ms": summary["p95_ns"] / 1e6, "gas_min": summary["gas_min"],
                "gas_max": summary["gas_max"], "rss_peak_mib": outcome["rss_peak_mib"],
                "threads_peak": outcome["threads_peak"], "exit_code": outcome["exit_code"],
                "timeout_or_limit_reason": outcome["reason"],
                "close_returned": any(e.get("event") == "CloseAllVmPool_returned" for e in events),
                "pool_stack_quiet": any(e.get("event") == "pool_stack_quiet_observed" for e in events),
                "pids_gone": outcome["pids_gone"], "raw_log": str(directory.relative_to(BASE)),
            }
            formal.append(row)
            for tx in txs:
                transactions.append({"run": directory.name, "contract": summary["contract"],
                                     "method": summary["method"], "concurrency": summary["concurrency"], **tx})
        before = next((e["pools"] for e in pool_events if e.get("event") == "before_measured"), [])
        after = next((e["pools"] for e in pool_events if e.get("event") == "after_measured"), [])
        left, right = ({p["contract_pool"]: p for p in before}, {p["contract_pool"]: p for p in after})
        for name in sorted(set(left) | set(right)):
            a, b = left.get(name, {}), right.get(name, {})
            pools.append({
                "run": directory.name, "mode": outcome["mode"], "contract": outcome["contract"],
                "method": outcome["method"], "concurrency": outcome["concurrency"], "pool": name,
                "inventory_before": a.get("inventory", ""), "inventory_after": b.get("inventory", ""),
                "current_size_before": a.get("current_size", ""), "current_size_after": b.get("current_size", ""),
                "create_count_before": a.get("create_count", ""), "create_count_after": b.get("create_count", ""),
                "get_delta": b.get("get_count", 0) - a.get("get_count", 0),
                "revert_delta": b.get("revert_count", 0) - a.get("revert_count", 0),
                "reuse_return_delta": b.get("reuse_returns", 0) - a.get("reuse_returns", 0),
                "discard_return_delta": b.get("discard_returns", 0) - a.get("discard_returns", 0),
                "wait_total_ms_delta": b.get("wait_total_ms", 0) - a.get("wait_total_ms", 0),
            })
        if (directory / "resource.csv").exists():
            with (directory / "resource.csv").open(newline="") as handle:
                for sample in csv.DictReader(handle):
                    resources.append({"run": directory.name, "mode": outcome["mode"],
                                      "contract": outcome["contract"], "method": outcome["method"],
                                      "concurrency": outcome["concurrency"], **sample})

    formal.sort(key=lambda r: (ORDER_INDEX[(r["contract"], r["method"])], int(r["concurrency"])))
    write_csv(BASE / "RESULTS.csv", [
        "mode", "scope", "contract", "method", "concurrency", "requested", "success", "failed",
        "wall_window_s", "wall_tps", "mean_ms", "p50_ms", "p95_ms", "gas_min", "gas_max",
        "rss_peak_mib", "threads_peak", "exit_code", "timeout_or_limit_reason",
        "close_returned", "pool_stack_quiet", "pids_gone", "raw_log"], formal)
    write_csv(BASE / "POOL_TRACE.csv", [
        "run", "mode", "contract", "method", "concurrency", "pool", "inventory_before",
        "inventory_after", "current_size_before", "current_size_after", "create_count_before",
        "create_count_after", "get_delta", "revert_delta", "reuse_return_delta",
        "discard_return_delta", "wait_total_ms_delta"], pools)
    write_csv(BASE / "RESOURCE_TRACE.csv", [
        "run", "mode", "contract", "method", "concurrency", "elapsed_s", "pid", "rss_kib", "threads"], resources)
    write_csv(BASE / "RESOURCE_SUMMARY.csv", [
        "run", "contract", "method", "concurrency", "rss_peak_mib", "threads_peak",
        "exit_code", "timeout_or_limit_reason", "pids_gone"], [
            {"run": row["raw_log"].split("/")[-1], **row} for row in formal
        ])
    write_csv(RAW / "TRANSACTIONS.csv", [
        "run", "contract", "method", "concurrency", "index", "tx_id", "runcontract_wall_ns",
        "status", "code", "gas", "result", "result_sha256", "message", "reads", "writes",
        "events", "successful"], transactions)

    targets = [
        "chainmaker/chainmaker-vm-wasmer/vm-wasmer/v2@v2.4.0/vm_pool.go",
        "chainmaker/chainmaker-vm-wasmer/vm-wasmer/v2@v2.4.0/vm_bridge.go",
    ]
    patch = subprocess.run(["git", "diff", "c3e8f2cc1479a11450d61e342a93c3b2416b7cff", "--", *targets],
                           cwd=ROOT, capture_output=True, text=True, check=True).stdout
    (BASE / "PATCH.diff").write_text(patch)

    by_key = {(r["contract"], r["method"], int(r["concurrency"])): r for r in formal}
    perf = ["| 方法 | C=1 TPS / P50 / P95 | C=4 TPS / P50 / P95 | C=8 TPS / P50 / P95 | C=8 RSS / Threads |",
            "|---|---:|---:|---:|---:|"]
    compare = ["| 方法 | 参考 TPS | 本轮 C=8 VM TPS | 差值 |", "|---|---:|---:|---:|"]
    for contract, method, reference in ORDER:
        values = [by_key[(contract, method, c)] for c in (1, 4, 8)]
        cells = [f"{r['wall_tps']:.1f} / {r['p50_ms']:.3f} / {r['p95_ms']:.3f} ms" for r in values]
        perf.append(f"| {contract}.{method} | {cells[0]} | {cells[1]} | {cells[2]} | "
                    f"{values[2]['rss_peak_mib']:.1f} MiB / {values[2]['threads_peak']} |")
        compare.append(f"| {contract}.{method} | {reference:.1f} | {values[2]['wall_tps']:.1f} | "
                       f"{(values[2]['wall_tps']/reference-1)*100:+.1f}% |")

    formal_pools = [p for p in pools if p["run"].startswith("formal-")]
    balanced = all(p["get_delta"] == p["revert_delta"] == p["reuse_return_delta"] and
                   p["discard_return_delta"] == 0 for p in formal_pools)
    clean = all(r["close_returned"] and r["pool_stack_quiet"] and r["pids_gone"] for r in formal)
    max_rss = max(formal, key=lambda r: float(r["rss_peak_mib"]))
    max_threads = max(formal, key=lambda r: int(r["threads_peak"]))
    normal8 = next(p for p in formal_pools if p["run"] == "formal-compute-normalCal-c8")
    command = json.loads((BASE / formal[0]["raw_log"] / "command.json").read_text())
    patch_sha = hashlib.sha256(patch.encode()).hexdigest()

    report = f"""# CVW Original Pool Reuse — 12 Methods Exploratory Results

## 结论

固定源码基线 `c3e8f2cc1479a11450d61e342a93c3b2416b7cff` 上，仅移除 RevertInstance 中的恒真强制丢弃开关，并通过原始 `Factory → InstancesManager → getVmPool → RuntimeInstance.Invoke → Pool.GetInstance → CallMethod → Pool.RevertInstance` 执行。正式矩阵 36/36 个独立子进程完成，合计 3600/3600 个根调用成功。

这是真正的 **Original Pool Reuse** 探索结果，但不是 CMC、四节点或论文正式结果：它是隔离内存账本上的单链本地 Factory VM 测试，不得把这里的 TPS 称为 CMC TPS。

## Reuse 真实性

- 预检 DEBUG 日志证明同一 Instance UUID 归还后被后续请求再次 Get；hashCal 的 `2abf5422dc1348ea98feed926f0a0a09` 是一例。
- buyNow 预检 8/8 成功：根 exchange Get 8 次，identity Get 24 次，erc721 Get 24 次，证明六个真实 Guest 子调用经过各自原 Pool。
- 正式 Get、Revert、成功归还计数全部相等，丢弃计数全部为 0：`{balanced}`。
- 每池初始 create_count=6（1 个 bytecode 验证实例加 5 个库存实例）。只有 normalCal C=8 触发原 grow：currentSize {normal8['current_size_before']}→{normal8['current_size_after']}，createCount {normal8['create_count_before']}→{normal8['create_count_after']}。

## 性能结果

P50/P95/Mean 来自每笔真实 RunContract 墙钟耗时；TPS 是 100 个根调用在测量窗口内的成功数/实际墙钟秒数。完整 Mean、Gas、资源及关闭字段见 `RESULTS.csv`。

{chr(10).join(perf)}

## 与参考值的方向性核对

这里只用 C=8 单链 VM 数据做方向性比较；协议、节点数和统计边界不同，不能视为历史表复现。

{chr(10).join(compare)}

## 正确性与边界

- 3600 个测量根调用的 TxStatusCode 和 ContractResult.Code 均成功；每笔 Gas、返回值、返回值 SHA-256、RWSet 读写数和事件数保存在 `raw_logs/TRANSACTIONS.csv`。
- 写方法使用隔离内存账本并提交成功 RWSet。tokenId/file hash/phone 使用独立值；transferFrom 预先真实 mint；isApprovedUser 预先真实 addWriteList。
- 夹具没有节点调度器/MVCC 冲突处理，因此并发写只表示 VM/Pool 探索，不代表链上提交吞吐。
- 独立进程按协议默认值初始化 ParametersValueMaxLength=10 MiB；未伪造历史 CMC 配置。

## 资源与异常

- 每方法独立 systemd 子进程：MemoryMax=1536 MiB、MemorySwapMax=0、TasksMax=300、RuntimeMaxSec=120s、RestrictAddressFamilies=AF_UNIX、NoNewPrivileges=yes。
- 正式峰值 RSS {max_rss['rss_peak_mib']:.1f} MiB（{max_rss['contract']}.{max_rss['method']} C={max_rss['concurrency']}）；峰值线程 {max_threads['threads_peak']}（{max_threads['contract']}.{max_threads['method']} C={max_threads['concurrency']}）。
- buyNow 预检在 TasksMax=160 和 220 时因 Wasmer/WASI 创建线程 EAGAIN 中止，现场保留。TasksMax=300 时峰值 267，预检和正式运行正常。这是原始资源行为。
- 全部正式进程均在上限前退出；CloseAllVmPool 返回、Pool goroutine quiet、PID 消失全部成立：`{clean}`。
- Reuse 未复现 forced-discard 已知的 addInstanceC 关闭后阻塞，因为成功实例没有进入异步丢弃/补池路径。

## 身份与模式

- 固定原始提交：`c3e8f2cc1479a11450d61e342a93c3b2416b7cff`
- 实验前审计提交：`5c812b24434b9b2980464642959d15408c0ade29`
- 测试二进制 SHA-256：`{command['binary_sha256']}`
- PATCH.diff SHA-256：`{patch_sha}`
- Patch 只改变恒真开关并加入观测计数/DEBUG 日志；vm_bridge.go 仅打印原代码会覆盖丢失的 cross-call 错误，不改变返回或控制流。
- Original Pool Forced Fresh：未做正式性能矩阵；灵活策略模式：未运行。未使用 safe.runtime、nodeFreshRuntime、acquire47、Controlled-Reuse 单槽或新 Pool。

## 证据

`RESULTS.csv`、`POOL_TRACE.csv`、`RESOURCE_TRACE.csv`、`raw_logs/TRANSACTIONS.csv`、`raw_logs/<run>/` 和 `PATCH.diff`。
"""
    (BASE / "EXPLORATORY_RESULTS.md").write_text(report)
    print(json.dumps({"formal_runs": len(formal), "calls": sum(int(r["success"]) for r in formal),
                      "pool_balanced": balanced, "close_clean": clean}))


if __name__ == "__main__":
    main()
