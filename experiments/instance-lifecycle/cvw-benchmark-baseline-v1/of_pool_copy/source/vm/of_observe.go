package wasmer

// Observation only: no admission, inventory, refill or lifecycle decisions.
import (
    "encoding/json"
    "os"
    "path/filepath"
    "strconv"
    "sync"
    "sync/atomic"
    "time"
)
type ofPoolObservation struct {
    Gets uint64
    WaitNS uint64
    WaitMaxNS uint64
    EmptyWaits uint64
    InventoryMin int64
    Creates uint64
    CreateNS uint64
    CreateMaxNS uint64
    CreateErrors uint64
    GrowCalls uint64
    GrowRequested uint64
    RefillCalls uint64
    CopyCount uint64
}
func ofMax(p *uint64, n uint64) { for { old:=atomic.LoadUint64(p);if n<=old || atomic.CompareAndSwapUint64(p,old,n){return} } }
func (s *ofPoolObservation) get(d time.Duration, inventory int, empty bool) {
    if s==nil{return}
    atomic.AddUint64(&s.Gets,1);atomic.AddUint64(&s.WaitNS,uint64(d));ofMax(&s.WaitMaxNS,uint64(d))
    if empty {atomic.AddUint64(&s.EmptyWaits,1)}
    if empty {inventory=0}
    for {old:=atomic.LoadInt64(&s.InventoryMin);if int64(inventory)>=old || atomic.CompareAndSwapInt64(&s.InventoryMin,old,int64(inventory)){break}}
}
func (s *ofPoolObservation) created(d time.Duration, ok bool) {
    if s==nil{return}
    atomic.AddUint64(&s.Creates,1);atomic.AddUint64(&s.CreateNS,uint64(d));ofMax(&s.CreateMaxNS,uint64(d))
    if !ok {atomic.AddUint64(&s.CreateErrors,1)}
}
func (s *ofPoolObservation) grow(n int32) {
    if s==nil{return}
    atomic.AddUint64(&s.GrowCalls,1);atomic.AddUint64(&s.GrowRequested,uint64(n))
    if n==1 {atomic.AddUint64(&s.RefillCalls,1)}
}
type ofEntry struct{contract,version string;stats *ofPoolObservation}
var ofRegistry struct{sync.Mutex;pools []ofEntry}
var ofWriter sync.Once
func ofRegister(p *vmPool) {
    p.ofObserve=&ofPoolObservation{InventoryMin:defaultMaxSize}
    ofRegistry.Lock();ofRegistry.pools=append(ofRegistry.pools,ofEntry{p.contractId.Name,p.contractId.Version,p.ofObserve});ofRegistry.Unlock()
    ofWriter.Do(func(){if dir:=os.Getenv("OF_METRICS_DIR");dir!="" {go ofWrite(dir)}})
}
func ofWrite(dir string) {
    if os.MkdirAll(dir,0700)!=nil{return}
    file,err:=os.OpenFile(filepath.Join(dir,strconv.Itoa(os.Getpid())+".jsonl"),os.O_CREATE|os.O_APPEND|os.O_WRONLY,0600);if err!=nil{return}
    defer file.Close();encoder:=json.NewEncoder(file)
    for range time.NewTicker(time.Second).C {
        ofRegistry.Lock();pools:=append([]ofEntry(nil),ofRegistry.pools...);ofRegistry.Unlock()
        for _,p:=range pools {
            s:=p.stats
            values:=map[string]interface{}{"pid":os.Getpid(),"contract":p.contract,"version":p.version,"time_ns":time.Now().UnixNano(),"gets":atomic.LoadUint64(&s.Gets),"wait_ns":atomic.LoadUint64(&s.WaitNS),"wait_max_ns":atomic.LoadUint64(&s.WaitMaxNS),"empty_waits":atomic.LoadUint64(&s.EmptyWaits),"inventory_min":atomic.LoadInt64(&s.InventoryMin),"creates":atomic.LoadUint64(&s.Creates),"create_ns":atomic.LoadUint64(&s.CreateNS),"create_max_ns":atomic.LoadUint64(&s.CreateMaxNS),"create_errors":atomic.LoadUint64(&s.CreateErrors),"grow_calls":atomic.LoadUint64(&s.GrowCalls),"grow_requested":atomic.LoadUint64(&s.GrowRequested),"refill_calls":atomic.LoadUint64(&s.RefillCalls),"copy_count":atomic.LoadUint64(&s.CopyCount)}
            encoder.Encode(values)
        }
    }
}
