package wasmer
import("testing";"os";"encoding/json";"fmt";"sync";"time";"runtime";"strconv";"strings";"crypto/sha256";"syscall";"encoding/hex";common "chainmaker.org/chainmaker/pb-go/v2/common";vm "chainmaker.org/chainmaker/vm/v2")
func TestStep45B(t *testing.T){
 var cfg e38Case;data,err:=os.ReadFile(os.Getenv("E38_CASE_FILE"));if err!=nil||json.Unmarshal(data,&cfg)!=nil{t.Fatal("case")}
 workers,_:=strconv.Atoi(os.Getenv("S41_WORKERS"));n,_:=strconv.Atoi(os.Getenv("S41_N"));if workers<1||workers>8||n<workers||n>8{t.Fatal("bounded sample")}
 fs:=make([]*s21cFixture,workers);for i:=range fs{fs[i]=s21cPrepare(t,os.Getenv("D_MANIFEST"),os.Getenv("D_OUTPUT"))}
 m:=NewInstancesManager(ChainId);if m.safe==nil||m.safeErr!=nil{t.Fatalf("owner %v",m.safeErr)}
 defer func(){if e:=m.StopVM();e!=nil{t.Error(e)};x:=m.safe.artifacts.snapshot();if x.Entries!=0||x.Bytes!=0{t.Error("artifact retained after Stop")};e39Emit(map[string]interface{}{"event":"step45_stop","artifact":x})}()
 for _,f:=range fs{f.manager.(*vm.VmManagerImpl).InstanceManagers[common.RuntimeType_WASMER]=m}
 names:=[]string{cfg.Contract};if cfg.Contract=="exchange"{names=[]string{"identity","erc721","exchange"}}
 cold:=time.Now();for _,name:=range names{args:=map[string]string{};if name=="erc721"{args=map[string]string{"name":"huanletoken","symbol":"hlt","tokenURI":"https://chainmaker.org.cn"}};r:=fs[0].run("init-"+name,name,"init_contract","s41-init-"+name,args);if r.Result.Code!=0||r.Status!=0{t.Fatalf("init %+v",r.Result)}}
 for i,step:=range cfg.Setup {r:=fs[0].run(fmt.Sprint("setup-",i),cfg.Contract,step.Method,fmt.Sprint("s45b-setup-",i),step.Params);if r.Status!=0||r.Result.Code!=0{t.Fatalf("real prerequisite %s %+v",step.Method,r.Result)}};initialHistory:=cloneHistory45B(fs[0].snapshot.store.history);initial:=e22Clone(fs[0].snapshot.ledger);initialHash:=fs[0].snapshot.hash()
 run:=func(f *s21cFixture,phase string,i int)*s21cReceipt{f.snapshot.ledger=e22Clone(initial);f.snapshot.store.history=cloneHistory45B(initialHistory);h:=sha256.Sum256([]byte(fmt.Sprintf("%s/%s/%s/%d",cfg.Case,os.Getenv("E38_BATCH"),phase,i)));tx:=hex.EncodeToString(h[:]);r:=f.run(fmt.Sprintf("%s-%d",phase,i),cfg.Contract,cfg.Method,tx,cfg.Params);if r.Status!=0||r.Result.Code!=0||r.BeforeHash!=initialHash{t.Errorf("execution: %+v",r.Result)};if cfg.Expected!=""&&!strings.HasPrefix(string(r.Result.Result),cfg.Expected){t.Errorf("result %s",r.Result.Result)};if cfg.Contract=="exchange"{if f.state("erc721","tokenIds",cfg.Params["tokenId"])!=cfg.Params["to"]{t.Error("token owner")};s41Mu.Lock();count:=0;for _,v:=range s41Events{if v["event"]=="invoke_end"&&v["tx_id"]==tx{count++;if v["code"]!=uint32(0){t.Error("child code")}}};s41Mu.Unlock();if count!=7{t.Errorf("root+six actual native calls=%d",count)}};s45bBusiness(t,f,cfg,r);return r}
 var warm []*s21cReceipt;for i:=0;i<2;i++{warm=append(warm,run(fs[0],"warmup",i))}
 coldNS:=time.Since(cold).Nanoseconds();warmEvents:=s41Drain();warmCosts:=e39bDrain();e38Drain()
 results:=make([]*s21cReceipt,n);ready:=sync.WaitGroup{};done:=sync.WaitGroup{};start:=make(chan struct{});ready.Add(workers);done.Add(workers)
 var mem0,mem1 runtime.MemStats;runtime.ReadMemStats(&mem0)
 for w:=0;w<workers;w++{go func(id int){defer done.Done();ready.Done();<-start;for i:=id;i<n;i+=workers{results[i]=run(fs[id],"formal",i)}}(w)}
 ready.Wait();var cpu0,cpu1 syscall.Rusage;syscall.Getrusage(syscall.RUSAGE_SELF,&cpu0);begin:=time.Now();close(start);done.Wait();window:=time.Since(begin).Nanoseconds();syscall.Getrusage(syscall.RUSAGE_SELF,&cpu1);runtime.ReadMemStats(&mem1)
 events:=s41Drain();costs:=e39bDrain();m.safe.owner.mu.Lock();accepted:=m.safe.owner.accepted;m.safe.owner.mu.Unlock();if accepted>32||len(results)!=n{t.Fatal("budget/count")}
 row:=map[string]interface{}{"event":"window","case":cfg.Case,"variant":os.Getenv("S41_VARIANT"),"batch":os.Getenv("E38_BATCH"),"workers":workers,"n":n,"wall_ns":window,"cold_setup_warmup_ns":coldNS,"receipts":results,"warmup":warm,"warmup_events":warmEvents,"warmup_costs":warmCosts,"node_events":events,"artifact_costs":costs,"accepted":accepted,"mallocs":mem1.Mallocs-mem0.Mallocs,"alloc_bytes":mem1.TotalAlloc-mem0.TotalAlloc,"heap_after":mem1.HeapAlloc,"gc_count":mem1.NumGC-mem0.NumGC,"gc_pause_ns":mem1.PauseTotalNs-mem0.PauseTotalNs,"native_execution":"one fixed OS thread, synchronous children","registry":m.safe.artifacts.snapshot(),"formal_cpu_ns":usage45B(cpu1)-usage45B(cpu0),"detail_enabled":detail45}
 b,_:=json.Marshal(row);fmt.Printf("STEP41 %s\n",b)
}
