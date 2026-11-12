# Four-node environment

The node matrix used an isolated `chainmaker-go` worktree at `/home/frankie/mygitprojects/.worktrees/chainmaker-baseline-v1`, based on commit `86894c25c12cd633568c5fbe839ecaf16d7e3312`. Its local dependency metadata was committed after the run as `e61ce2baf9777fb413f88d864ae7ff4f49053292`. The dirty primary worktree was not modified, stashed, reset, or cleaned.

The built node binary SHA-256 is `1f1c963d16cdf3e15c0d482e54abccb6bd2d2f9da562055888ab2c1ae5ab9472`. The pre-existing release binary was retained as `chainmaker.pre-baseline-v1` with SHA-256 `effa1348abd574f05cd4177aece545147fd4e61ecce6d2fb5933a91de033adf8`. Native library SHA-256 remained `dcdfa7164c58856f6e0c01597fd52c9a4c5f7da772751e3a874f7333612c3db9`.

`chainmaker.org/chainmaker/vm-wasmer/v2` resolved to `.baseline-deps/vm-wasmer-v2`. That metadata shim declares Go 1.19, while all VM Go files and native entries are symlinks to the baseline CVW worktree at commit `53357887195d3990b57e4feae88fab134a263937`, whose fixed source ancestor is `c3e8f2cc1479a11450d61e342a93c3b2416b7cff`. This was necessary because the old node network stack panicked when built with Go 1.24; the four preflight panic logs are preserved under `NODE_RAW_LOGS/`. The final binary was built with Go 1.19.0. No VM or Pool implementation was changed for the node stage.

The isolated cluster used PermissionWithCert, four nodes, `loop_num=100`, `thread_num=4`, `climb_time=0`, `sleep_time=10`, and `add_option=no`. Ports were isolated to P2P 21301-21304 and RPC 22301-22304 because the standard ports were already occupied. Every formal run saved all four post-start, pre-pressure `/proc/<pid>/environ` files: BASE-R contains `CM_WASMER_FORCE_NO_REUSE=0`, BASE-F contains `CM_WASMER_FORCE_NO_REUSE=1`. The archive hook also saved environments for processes still alive at the end of the run.

The Toolkit Guest set came from `chainmaker-performance-test/contract/claim_demo`. Its hashes are in each run's `toolkit_guest_sha256.txt`. It is intentionally independent from the VM TestInvoke Guest set; results across the two tables are not treated as absolute ratios.

Each method/mode used an external 600-second command timeout and a 180-second transaction-pool drain timeout. The retry2 watchdog terminated a run if a node exited early or exceeded 4 GiB RSS. `mint BASE-F` predates that watchdog and was manually terminated after one node exited and the remaining nodes reached 5.8-8.1 GiB RSS. This node-level cap differs from the earlier 1536 MiB single-process VM TestInvoke cgroup; it is recorded rather than retroactively described as the same limit.

The node binary was stopped after the matrix and no ChainMaker or benchmark process remains. Raw node logs, Gas lines, VM lines, process environments, configuration, resource samples, binary hashes, and Guest hashes were archived before the Toolkit clean step.
