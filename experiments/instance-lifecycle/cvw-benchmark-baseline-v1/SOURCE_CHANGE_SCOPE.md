# Source change scope

Relative to parent `c845afa369738b6c2234109f4acab7fbdf5a3934`:

- `vm_pool.go`: process-start mode flag plus one condition, `forceNoReuse || p.shouldDiscard(instance)`.
- `runtime_test.go`: structured per-call/summary output, percentile calculation, deterministic baseline parameters, and isolated snapshot commit.
- `baseline_v1_test.go`: test-only 37-method parameters and same-contract initialization/setup.
- `init_test.go`: test-only SnapshotMock canonical ledger lookup and commit helper.

No error threshold, panic behavior, Pool capacity, refresh/grow loop, Store/WASI/Module protocol, Guest WASM, Native Wasmer, or Gas implementation was changed.

For the four-node stage, chainmaker-go was checked out separately at `86894c25c12cd633568c5fbe839ecaf16d7e3312`. Only local module resolution/build metadata and isolated release configuration changed. The node harness copy changed paths, added a drain-timeout flag already supported by its parallel package, and inserted a pre-clean archive hook; the TPS parser and formula in `parallel/parallel_claim.go` were not changed. The VM/Pool source was not changed during the node stage.
