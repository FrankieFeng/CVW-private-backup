# CVW Benchmark Baseline V1 Protocol

BASE-R and BASE-F use one test binary and the original `RuntimeInstance.InvokeTime -> vmPool` path. The only mode input is `CM_WASMER_FORCE_NO_REUSE`: `0` returns successful instances according to `shouldDiscard`; `1` restores the source snapshot's unconditional discard behavior. Error discard policy remains unchanged.

VM Invoke TPS is `successCnt / sum(executionTime)` as emitted by `runInvokeWithConfig`. It is not harness wall TPS or chain TPS. Every method/mode/batch is a separate process under 1536 MiB memory, no swap, 300 tasks, 120 seconds, and AF_UNIX-only networking.

The test-only `TestInvoke` fixture was extended identically for both modes to provide deterministic unique write keys, contract initialization, same-contract setup state, RWSet commit into an isolated in-memory snapshot, and structured correctness/timing output. The measured entry remains `TestInvoke -> runInvokeWithConfig -> RuntimeInstance.InvokeTime`; setup calls occur before the measured loop. No Factory Harness timing is substituted. The unmodified stock-TestInvoke preflight is retained under `raw_logs/stock-testinvoke-preflight/`.

The historical `压测操作说明(1).md` was named by the protocol but was not present in the searched workspace on 2026-11-12. Runs must not be described as reproducing that document until the source file is supplied or found.

The stock `TestInvoke` uses an uncommitted `SnapshotMock` and cannot establish real cross-contract dependencies. `exchange.buyNow` and `identity.callerAddress` are therefore labelled `VM_INVOKE_CROSS_CONTRACT_INCOMPLETE` at the VM TestInvoke layer regardless of a top-level return code.

All eight current TestInvoke Guest SHA-256 values differ from the eight toolkit/Wang-benchmark candidates. Because the operation guide is missing, no Guest was silently replaced; both identities are frozen in `GUEST_MANIFEST.csv`.

## Four-node VM-log protocol

The node experiment is a separate protocol and intentionally uses the Toolkit `contract/claim_demo` Guests. It does not require byte identity with TestInvoke. BASE-R and BASE-F within the node table use the same Toolkit Guest hashes.

The isolated node source is chainmaker-go `86894c25c12cd633568c5fbe839ecaf16d7e3312`, with its local vm-wasmer resolution directed to the current baseline worktree. The executed path is the stock `Factory -> InstancesManager -> Runtime -> vmPool -> GetInstance -> Invoke -> RevertInstance` path. BASE-R sets `CM_WASMER_FORCE_NO_REUSE=0`; BASE-F sets it to `1`. All four live process environments were read from `/proc/<pid>/environ` and archived for every formal run.

The pressure config is PermissionWithCert, four nodes, total `thread_num=4`, `loop_num=100`, `climb_time=0`, `sleep_time=10`, and `add_option=no`. Thus each run submits 400 unique TxIDs. A normal target method produces 1600 VM rows because all four nodes execute each transaction.

The unchanged Toolkit calculation is `sum(matched target vm_factory.go:438 rows) / (global maximum endTime - global minimum startTime)`. It is called **4-node VM-log TPS**, not chain-success TPS. Runs with replayed rows, missing rows, nonzero contract results, inter-node Gas divergence, node exit, or watchdog termination remain in the evidence but are not accepted as comparable baselines.

Each retry2 run had a 600-second external timeout, a 180-second pool-drain timeout, and a 4 GiB per-node RSS watchdog. The earlier `mint BASE-F` run was manually stopped after a node exit and severe RSS growth. Logs and process evidence were archived before any clean operation.
