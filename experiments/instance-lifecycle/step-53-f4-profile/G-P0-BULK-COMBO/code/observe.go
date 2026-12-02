package wasmer

import (
    "sync/atomic"
    "time"
)

// Assigned in four independent links. Optimizations stay in their existing helpers.
var step53GGroup string
var step53GInventory atomic.Pointer[freshInventory]

type gRequestTiming struct {
    submitted, started, acquired, finished time.Time
    acquireNS, startNS, marshalNS, allocateNS, moveNS, closeNS int64
}

// Only the serial fixture consumer mutates this observation. The producer
// constructs private instances and never reads per-request instrumentation.
var step53GCurrent *gRequestTiming
