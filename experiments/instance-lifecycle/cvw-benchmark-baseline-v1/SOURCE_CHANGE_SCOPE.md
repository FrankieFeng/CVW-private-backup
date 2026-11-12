# Source change scope

Relative to parent `c845afa369738b6c2234109f4acab7fbdf5a3934`:

- `vm_pool.go`: process-start mode flag plus one condition, `forceNoReuse || p.shouldDiscard(instance)`.
- `runtime_test.go`: structured per-call/summary output, percentile calculation, deterministic baseline parameters, and isolated snapshot commit.
- `baseline_v1_test.go`: test-only 37-method parameters and same-contract initialization/setup.
- `init_test.go`: test-only SnapshotMock canonical ledger lookup and commit helper.

No error threshold, panic behavior, Pool capacity, refresh/grow loop, Store/WASI/Module protocol, Guest WASM, Native Wasmer, or Gas implementation was changed.
