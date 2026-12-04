package wasmer
import("testing";"os";"encoding/json";"fmt";"time";"strconv";"crypto/sha256";"encoding/hex";"context";"syscall";common "chainmaker.org/chainmaker/pb-go/v2/common";vm "chainmaker.org/chainmaker/vm/v2")
func TestStep47(t *testing.T){
 var c e38Case;bb,e:=os.ReadFile(os.Getenv("E38_CASE_FILE"));if e!=nil||json.Unmarshal(bb,&c)!=nil{t.Fatal("case")};n,_:=strconv.Atoi(os.Getenv("S41_N"));if n<3||n>8{t.Fatal("bounded 3..8")}
 f:=s21cPrepare(t,os.Getenv("D_MANIFEST"),os.Getenv("D_OUTPUT"));m:=NewInstancesManager(ChainId);if m.safe==nil||m.safeErr!=nil{t.Fatal(m.safeErr)}
 defer func(){if e:=m.StopVM();e!=nil{t.Error(e)};s:=m.safe.artifacts.snapshot();if s.Entries!=0||s.Bytes!=0||!s.Closed{t.Error("artifact Stop")}}()
 f.manager.(*vm.VmManagerImpl).InstanceManagers[common.RuntimeType_WASMER]=m
 names:=[]string{c.Contract};if c.Contract=="exchange"{names=[]string{"identity","erc721","exchange"}}
 cold:=time.Now()
 for _,name:=range names{params:=map[string]string{};if name=="erc721"{params=map[string]string{"name":"huanletoken","symbol":"hlt","tokenURI":"https://chainmaker.org.cn"}};r:=f.run("init-"+name,name,"init_contract","s47-init-"+name,params);if r.Status!=0||r.Result.Code!=0{t.Fatal(r.Result)}}
 for i,s:=range c.Setup{r:=f.run(fmt.Sprint("setup-",i),c.Contract,s.Method,fmt.Sprint("s47-setup-",i),s.Params);if r.Status!=0||r.Result.Code!=0{t.Fatal(r.Result)}}
 initial:=e22Clone(f.snapshot.ledger);history:=cloneHistory45B(f.snapshot.store.history);initialHash:=f.snapshot.hash();coldNS:=time.Since(cold).Nanoseconds();s41Drain();e39bDrain()
 receipts:=make([]*s21cReceipt,0,n);timings:=[]map[string]interface{}{};var cpu0,cpu1 syscall.Rusage;syscall.Getrusage(syscall.RUSAGE_SELF,&cpu0);start:=time.Now();var repeatedStart time.Time
 for i:=0;i<n;i++{if i==1{repeatedStart=time.Now()};f.snapshot.ledger=e22Clone(initial);f.snapshot.store.history=cloneHistory45B(history);h:=sha256.Sum256([]byte(fmt.Sprintf("%s/%s/target/%d",c.Case,os.Getenv("E38_BATCH"),i)));tx:=hex.EncodeToString(h[:]);b:=time.Now();r:=f.run(fmt.Sprint("target-",i),c.Contract,c.Method,tx,c.Params);timings=append(timings,map[string]interface{}{"index":i,"wall_ns":time.Since(b).Nanoseconds()});receipts=append(receipts,r)}
 responseWindow:=time.Since(start).Nanoseconds();repeatWindow:=time.Since(repeatedStart).Nanoseconds();closeBegin:=time.Now();if e:=m.safe.owner.Do(context.Background(),func()error{return m.safe.close47Root("series_end")});e!=nil{t.Fatal(e)};teardownNS:=time.Since(closeBegin).Nanoseconds();window:=time.Since(start).Nanoseconds();syscall.Getrusage(syscall.RUSAGE_SELF,&cpu1)
 for _,r:=range receipts{if r.BeforeHash!=initialHash{t.Fatal("ledger reset mismatch")};if os.Getenv("S47_MODE")!="R0"{s45bBusiness(t,f,c,r)}}
 events:=s41Drain();costs:=e39bDrain();for _,ev:=range events{if ev["native_safety_error"]==true{t.Fatalf("native safety guard: %v",ev)}}
 m.safe.owner.mu.Lock();accepted:=m.safe.owner.accepted;m.safe.owner.mu.Unlock();if accepted>32{t.Fatal("budget")}
 x:=map[string]interface{}{"case":c.Case,"variant":os.Getenv("S47_MODE"),"batch":os.Getenv("E38_BATCH"),"n":n,"cold_ns":coldNS,"wall_ns":window,"response_window_ns":responseWindow,"repeated_window_ns":repeatWindow,"teardown_ns":teardownNS,"repeated_lifecycle_ns":repeatWindow+teardownNS,"formal_cpu_ns":usage45B(cpu1)-usage45B(cpu0),"receipts":receipts,"call_timings":timings,"events":events,"costs":costs,"accepted":accepted,"expected":c.Expected,"initial_ledger":initialHash,"root_reuse":os.Getenv("S47_MODE")=="R0","detail_enabled":detail45};b,_:=json.Marshal(x);fmt.Printf("STEP47 %s\n",b)
}
