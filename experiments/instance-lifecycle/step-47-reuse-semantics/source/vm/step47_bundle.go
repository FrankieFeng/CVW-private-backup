package wasmer
import("fmt";"time";common "chainmaker.org/chainmaker/pb-go/v2/common";w "chainmaker.org/chainmaker/vm-wasmer/v2/wasmer-go")
type s47Bundle struct{scope *w.ManagedScope;instance *w.Instance;host *CMEnvironment;rec *nodeFreshCache;id uint64;uses int;live int;storeID string;started bool}
func(m *nodeFreshManager) acquire47(rec *nodeFreshCache,raw []byte,c *common.Contract,f map[string]interface{},id uint64,reuse bool)(b *s47Bundle,hit bool,err error){
 w.ManagedAssert()
 if reuse&&m.reuse47!=nil{b=m.reuse47;if b.rec!=rec{return nil,false,fmt.Errorf("root slot identity mismatch")};return b,true,nil}
 before:=w.ManagedCount();scope:=w.ManagedOpen("instance47");b=&s47Bundle{scope:scope,host:&CMEnvironment{},rec:rec,id:id};ok:=false
 defer func(){if !ok{if ce:=scope.Close();ce!=nil{err=fmt.Errorf("failed creation cleanup: %v; cause: %v",ce,err)}}else{scope.Suspend()}}()
 store:=w.NewStore(rec.store.Engine);b.storeID=fmt.Sprintf("%p",store.Inner())
 env,e:=w.NewWasiStateBuilder("step35").Finalize(store.Inner());if e!=nil{return nil,false,e}
 imports,e:=env.GenerateImportObject(store,rec.module);if e!=nil{return nil,false,e}
 imports,e=GetVmBridgeManager().GetImports(store,b.host,imports);if e!=nil{return nil,false,e}
 ni:=time.Now();b.instance,e=w.NewInstanceInStore(rec.module,imports,store);f["newinstance_ns"]=time.Since(ni).Nanoseconds();if e!=nil{return nil,false,e}
 f["compile_store_id"]=fmt.Sprintf("%p",rec.store.Inner())
 if rec.plan!=nil{cb:=time.Now();if e=rec.plan.restore(rec.module,b.instance,raw,c,m.config);e!=nil{return nil,false,e};f["copy_ns"]=time.Since(cb).Nanoseconds();f["range_count"]=len(rec.plan.Ranges);f["copy_bytes"]=rec.plan.e38CopyBytes}
 if e=env.Initialize(store,b.instance);e!=nil{return nil,false,e}
 start,e:=b.instance.Exports.GetWasiStartRawFunction();if e!=nil{return nil,false,e};sb:=time.Now();_,e=start.Call();f["start_ns"]=time.Since(sb).Nanoseconds();start.Close();if e!=nil&&e.Error()!="WASI exited with code: ExitCode::0"{return nil,false,e};b.started=true
 b.host.instance=b.instance;b.host.memory,e=b.instance.Exports.GetMemory("memory");if e!=nil{return nil,false,e}
 b.live=w.ManagedCount()-before;ok=true;return b,false,nil
}
func(m *nodeFreshManager)close47Bundle(b *s47Bundle)(err error){
 w.ManagedAssert();if b==nil{return nil};restore:=b.scope.Activate();defer restore()
 if b.started{if e:=CallDeallocate(b.instance);e!=nil{err=e}}
 if e:=b.scope.Close();e!=nil{err=e};return err
}
func(m *nodeFreshManager)close47Root(reason string)error{
 w.ManagedAssert();b:=m.reuse47;if b==nil{return nil};m.reuse47=nil
 before:=w.ManagedCount();begin:=time.Now();e:=m.close47Bundle(b)
 nodeEvent("root_reuse_closed",map[string]interface{}{"instance_id":b.id,"uses":b.uses,"close_ns":time.Since(begin).Nanoseconds(),"reason":reason})
 if e==nil&&w.ManagedCount()!=before-b.live{return fmt.Errorf("root Close count mismatch")};return e
}
