package wasmer

import "time"

func (i *freshInventory) sampleG(traffic *gTraffic, backlog, tick int) {
    expEmit("STEP53_G_SUPPLY",map[string]interface{}{
        "tick":tick,"elapsed_ns":time.Since(traffic.start).Nanoseconds(),
        "offered":traffic.offered.Load(),"submitted":traffic.submitted.Load(),"dropped":traffic.dropped.Load(),
        "completed":traffic.completed.Load(),"backlog":backlog,"depth":len(i.ready),
        "ready":i.delivered.Load(),"consumed":i.taken.Load(),"closed":i.closed.Load(),
        "empty":i.empty.Load(),"create_ns":i.createNS.Load(),"failures":i.createFailures.Load(),
        "depth_min":i.gDepthMin.Swap(4),"depth_max":i.gDepthMax.Swap(0),
    })
}
