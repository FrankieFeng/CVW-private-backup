# CVW Original Pool baseline V1

This directory contains two independent benchmark protocols. Table A is the completed single-process VM TestInvoke experiment; Table B is the real four-node Toolkit experiment completed on 2026-11-12. Their Guest binaries, state setup, request protocol, and TPS formula differ, so only Reuse/Fresh direction within a table is compared.

## Table A — VM Invoke

VM Invoke TPS is `successful Invoke calls / sum(RuntimeInstance.InvokeTime executionTime)`. It is not wall-clock throughput or chain TPS. The full 37-method table, batch data, correctness, pool traces, and shutdown data remain in `VM_INVOKE_RESULTS.csv`, `VM_INVOKE_BATCH_RESULTS.csv`, `CORRECTNESS.csv`, `POOL_TRACE.csv`, and `SHUTDOWN_STATUS.csv`.

| Historical method | Reuse TPS | Fresh TPS | Result |
|---|---:|---:|---|
| compute.bigNumCal | 4657.1 | 279.1 | valid |
| compute.hashCal | 6470.2 | 296.4 | valid |
| compute.normalCal | 13.0 | 13.0 | valid |
| erc721.mint | 3572.8 | 289.5 | Gas differs |
| erc721.setApprovalForAll2 | 7274.0 | 269.1 | valid |
| erc721.transferFrom | 2433.6 | 224.0 | Gas differs |
| exchange.buyNow | N/A | N/A | TestInvoke cross-contract setup incomplete |
| fact.saveAndFindByFileHash | 5292.5 | 285.0 | Gas differs |
| identity.addWriteList | 6965.4 | 296.6 | valid |
| identity.isApprovedUser | 10952.5 | 247.4 | valid |
| raffle.registRaffle | 4156.8 | 297.8 | Gas differs |
| itinerary.saveAndQueryHistory | N/A | N/A | current TestInvoke fixture unsupported |

## Table B — 4-node VM-log

This metric is the original Toolkit value:

```text
4-node VM-log TPS = matched target-method vm_factory.go:438 rows
                       / (global latest endTime - global earliest startTime)
```

The numerator sums repeated execution of the same submitted TxID on four nodes. It is **not** unique successful chain transactions per second. A normal run submitted 400 unique TxIDs and produced 1600 target-method rows. Values marked abnormal are retained as observations but are not comparable TPS baselines.

| Method | BASE-R TPS | BASE-F TPS | Classification | Main observation |
|---|---:|---:|---|---|
| compute.bigNumCal | 524.87 | 270.88 | valid / valid | Reuse 1.94x |
| compute.hashCal | 840.19 | 327.03 | valid / incomplete parse | Fresh tool parsed 1475 although archive has 1600 |
| compute.normalCal | 223.20 | 144.02 | valid / valid | Reuse 1.55x |
| erc721.mint | 40.08* | N/A | replay/error / node exit | R had 6789 rows and 149 errors; F reached 8.1 GiB |
| erc721.setApprovalForAll2 | 1224.37 | 418.80 | valid / valid | Reuse 2.92x |
| erc721.transferFrom | 1164.51 | 418.63 | valid / valid | Reuse 2.78x |
| exchange.buyNow | 1732.89* | N/A | replay / RSS cutoff | R had 6901 top-level rows; F stopped at 6.1 GiB |
| fact.saveAndFindByFileHash | 288.42* | 410.64 | incomplete / valid | R had 1582 rows and Gas divergence |
| identity.addWriteList | 599.73 | 261.58 | valid / valid | Reuse 2.29x |
| identity.isApprovedUser | 881.90 | 297.58 | valid / valid | Reuse 2.96x |
| raffle.registRaffle | 1312.68 | 304.43 | valid / valid | Reuse 4.31x |
| itinerary.saveAndQueryHistory | 1684.43* | N/A | replay / RSS cutoff | R had 7745 rows; F stopped at 4.2 GiB |

`*` means the tool emitted a numeric value but the run failed the normal 1600-row comparability criterion. Exact precision and raw classifications are in `NODE_VM_LOG_RESULTS.csv`; per-run settings are in `NODE_RUN_MANIFEST.csv`; correctness is in `NODE_CORRECTNESS.csv`.

## Did the nodes really use the original Pool?

Yes. The node binary follows `Factory -> InstancesManager -> RuntimeInstance.Invoke -> vmPool.GetInstance -> CallMethod -> vmPool.RevertInstance`. No safe runtime, nodeFreshRuntime, Step-47 acquire path, custom slot, replacement Owner, or alternative Pool was introduced.

The node logs show `init vm pool`, `startRefreshingLoop`, `new instance id`, pool growth, and wasiEnv acquisition. More importantly, normal BASE-R runs executed 1600 target calls while logging only 29-44 instance creations across all four nodes; paired BASE-F runs logged about 1652 creations. Every archived `/proc/<pid>/environ` confirms `CM_WASMER_FORCE_NO_REUSE=0` for R and `=1` for F. This is direct behavioral evidence that executed instances returned to and were obtained again from the original Pool; it is not merely Module-cache reuse.

## Correctness and failure observations

- Nine Reuse/Fresh run pairs reached a numeric Toolkit result in both modes. Seven pairs have normal 1600-row R/F data; `hashCal Fresh` has an incomplete live-log parse and `fact Reuse` has 18 missing node executions.
- `mint Reuse`, `buyNow Reuse`, and `itinerary Reuse` repeatedly executed the same 400 unique TxIDs, producing 6789, 6901, and 7745 target rows. Their numeric TPS is evidence only, not a baseline.
- `mint Fresh` lost one node and reached 8.1 GiB peak node RSS. `buyNow Fresh` and `itinerary Fresh` were stopped by the 4 GiB-per-node watchdog at 6.1 GiB and 4.2 GiB. No TPS was fabricated for these runs.
- Normal runs have result code 0 and identical inter-node Gas distributions. Detailed exceptions are in `NODE_CORRECTNESS.csv`.
- The original Pool's refresh/revert behavior can amplify execution and resource use. The experiment did not modify Pool, Store, Revert, refresh, Gas, Guest, or Runtime to hide those observations.

## Source and environment identity

- chainmaker-go isolated worktree base: `86894c25c12cd633568c5fbe839ecaf16d7e3312`
- chainmaker-go isolated dependency commit: `e61ce2baf9777fb413f88d864ae7ff4f49053292`
- CVW fixed source ancestor: `c3e8f2cc1479a11450d61e342a93c3b2416b7cff`
- baseline VM worktree commit used for build: `53357887195d3990b57e4feae88fab134a263937`
- node binary SHA-256: `1f1c963d16cdf3e15c0d482e54abccb6bd2d2f9da562055888ab2c1ae5ab9472`
- Toolkit binary SHA-256: `2301650bd4a63b515713dc0c58c6d5de2ad187c7d0e069961eee4e5157151b3c`
- config: PermissionWithCert, four nodes, total four send threads, 100 loops, zero climb time

The dirty primary `chainmaker-go` worktree was untouched. The historical `NODE_BLOCKERS.md` is retained unchanged: its five concerns were subsequently addressed through the isolated node worktree, explicit dependency/environment identity, copied Toolkit config, and independent Guest scope. That does not make the original audit wrong; it records the earlier state.

See `NODE_ENVIRONMENT.md` for build details, port isolation, resource controls, and binary backup identity. All node logs and evidence are under `NODE_RAW_LOGS/`; the 1766-file integrity list is `NODE_RAW_LOGS.sha256` (manifest SHA-256 `d3b8118ba2a72ee824bdac72b6bf7ca560c96eb99c659ac05cf12198bdabb0ea`). Preflight/zero-row directories remain as audit evidence but are excluded from the formal retry1/retry2 table.

The 37-method node expansion was not started after the priority 12 because three methods caused replay/resource failures and three Fresh runs exceeded safe resource bounds. This follows the instruction to continue only if resources allow; no new Runtime or repair was developed.
