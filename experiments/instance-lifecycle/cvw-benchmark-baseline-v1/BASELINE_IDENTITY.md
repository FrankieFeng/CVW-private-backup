# Baseline identity

- Base CVW: `c3e8f2cc1479a11450d61e342a93c3b2416b7cff`
- Reuse experiment parent: `c845afa369738b6c2234109f4acab7fbdf5a3934`
- VM report commit used by the node build: `53357887195d3990b57e4feae88fab134a263937`
- Binary SHA-256: `0db7aee09422320fdf4220d6020adec0238cd000b4d7d06d6f0b2917eeb684f9`
- Native Wasmer SHA-256: `dcdfa7164c58856f6e0c01597fd52c9a4c5f7da772751e3a874f7333612c3db9`
- BASE-R/BASE-F use the same binary. `CM_WASMER_FORCE_NO_REUSE` is the sole mode input.
- The current eight Guest files and toolkit Guest files are recorded separately in `GUEST_MANIFEST.csv`; no Guest was rebuilt or replaced.
- Four-node chainmaker-go base: `86894c25c12cd633568c5fbe839ecaf16d7e3312`
- Four-node binary SHA-256: `1f1c963d16cdf3e15c0d482e54abccb6bd2d2f9da562055888ab2c1ae5ab9472`
- Four-node Toolkit test binary SHA-256: `2301650bd4a63b515713dc0c58c6d5de2ad187c7d0e069961eee4e5157151b3c`
- The four-node Toolkit Guest set is independent from TestInvoke; R/F node modes use identical Toolkit bytes.
