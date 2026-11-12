# Four-node stage blockers

The 4-node VM-log matrix was not started:

1. The named protocol source `压测操作说明(1).md` is absent from the searched workspace.
2. `/home/frankie/mygitprojects/chainmaker-go` contains pre-existing uncommitted user changes and is detached at `86894c25c12cd633568c5fbe839ecaf16d7e3312`.
3. Its `go.mod` resolves vm-wasmer to `/home/frankie/mygitprojects/CVW/...`, not this baseline worktree, so it cannot prove BASE-R/BASE-F source identity.
4. The available toolkit `const_config.yml` has `loop_num=10`, not the required standard `100`.
5. The eight toolkit Guest binaries differ byte-for-byte from the TestInvoke Guests; the missing guide is needed to select the intended Guest set.

No cluster was started, stopped, reset, or cleaned. No user file outside this worktree was modified.
