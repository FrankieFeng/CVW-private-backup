# CVW Benchmark Baseline V1 Protocol

BASE-R and BASE-F use one test binary and the original `RuntimeInstance.InvokeTime -> vmPool` path. The only mode input is `CM_WASMER_FORCE_NO_REUSE`: `0` returns successful instances according to `shouldDiscard`; `1` restores the source snapshot's unconditional discard behavior. Error discard policy remains unchanged.

VM Invoke TPS is `successCnt / sum(executionTime)` as emitted by `runInvokeWithConfig`. It is not harness wall TPS or chain TPS. Every method/mode/batch is a separate process under 1536 MiB memory, no swap, 300 tasks, 120 seconds, and AF_UNIX-only networking.

The test-only `TestInvoke` fixture was extended identically for both modes to provide deterministic unique write keys, contract initialization, same-contract setup state, RWSet commit into an isolated in-memory snapshot, and structured correctness/timing output. The measured entry remains `TestInvoke -> runInvokeWithConfig -> RuntimeInstance.InvokeTime`; setup calls occur before the measured loop. No Factory Harness timing is substituted. The unmodified stock-TestInvoke preflight is retained under `raw_logs/stock-testinvoke-preflight/`.

The historical `压测操作说明(1).md` was named by the protocol but was not present in the searched workspace on 2026-11-12. Runs must not be described as reproducing that document until the source file is supplied or found.

The stock `TestInvoke` uses an uncommitted `SnapshotMock` and cannot establish real cross-contract dependencies. `exchange.buyNow` and `identity.callerAddress` are therefore labelled `VM_INVOKE_CROSS_CONTRACT_INCOMPLETE` at the VM TestInvoke layer regardless of a top-level return code.

All eight current TestInvoke Guest SHA-256 values differ from the eight toolkit/Wang-benchmark candidates. Because the operation guide is missing, no Guest was silently replaced; both identities are frozen in `GUEST_MANIFEST.csv`.
