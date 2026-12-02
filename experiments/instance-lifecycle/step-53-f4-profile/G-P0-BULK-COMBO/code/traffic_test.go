package wasmer

import (
    "fmt"
    "iter"
    "os"
    "strconv"
    "sync/atomic"
    "testing"
    "time"
)

type gArrival struct { target benchTarget; due, submitted time.Time }

type gTraffic struct {
    offered, submitted, dropped, completed atomic.Int64
    start time.Time
}

func gTargets(t *testing.T, c benchFixture, total *int, traffic *gTraffic) iter.Seq[gArrival] {
    return func(yield func(gArrival) bool) {
        rate, _ := strconv.Atoi(os.Getenv("STEP53_G_RATE"))
        seconds, _ := strconv.Atoi(os.Getenv("STEP53_G_SECONDS"))
        if rate == 0 {
            for _,target:=range c.Targets {
                *total++
                now:=time.Now(); if !yield(gArrival{target:target, due:now, submitted:now}) {return}
            }
            return
        }
        if len(c.Targets)!=1 || (c.Method!="ownerOf" && c.Method!="inputSize") || rate<1 || rate>5000 || seconds<1 || seconds>300 {
            t.Fatal("invalid Step53 open-loop load")
        }
        inv:=step53GInventory.Load()
        if inv==nil {t.Fatal("P0 inventory required for open loop")}
        queue:=make(chan gArrival,256)
        stop:=make(chan struct{})
        finished:=make(chan struct{})
        defer func(){close(stop);<-finished}()
        traffic.start=time.Now().Add(50*time.Millisecond)
        inv.sampleG(traffic, len(queue), 0)
        go func(){
            defer close(finished)
            defer close(queue)
            nextSample:=1
            for i:=0;i<rate*seconds;i++ {
                scheduledNS:=int64(i)*int64(time.Second)/int64(rate)
                due:=traffic.start.Add(time.Duration(scheduledNS))
                if delay:=time.Until(due); delay>0 {
                    timer:=time.NewTimer(delay)
                    select {case <-timer.C: case <-stop: timer.Stop();return}
                } else {
                    select {case <-stop: return; default:}
                }
                traffic.offered.Add(1)
                target:=c.Targets[0]
                target.Index=i
                target.TxID=benchID(fmt.Sprintf("%s/open/%d",os.Getenv("STEP53_G_BATCH"),i))
                select {
                case queue <- gArrival{target,due,time.Now()}: traffic.submitted.Add(1)
                default: traffic.dropped.Add(1)
                }
                if nextSample*rate==i+1 {
                    inv.sampleG(traffic,len(queue),nextSample)
                    nextSample++
                }
            }
        }()
        for arrival:=range queue {
            *total++
            if !yield(arrival){return}
            traffic.completed.Add(1)
        }
        expEmit("STEP53_G_OFFER",map[string]interface{}{"rate":rate,"seconds":seconds,
            "offered":traffic.offered.Load(),"submitted":traffic.submitted.Load(),"dropped":traffic.dropped.Load(),
            "completed":traffic.completed.Load(),"elapsed_ns":time.Since(traffic.start).Nanoseconds()})
        inv.sampleG(traffic,0,-1)
    }
}
