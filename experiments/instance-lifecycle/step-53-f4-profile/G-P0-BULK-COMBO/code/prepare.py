"""Compose the existing inventory and bulk patches in the G snapshot."""
from pathlib import Path
from difflib import unified_diff
import shutil
import sys

root, vm, tests = map(Path, sys.argv[1:])
diff = []
def change(path, pairs):
    before = path.read_text()
    text, sep, tail = before.partition("func (r *RuntimeInstance) InvokeTime") if path.name=="runtime.go" else (before,"","")
    for old,new in pairs:
        assert text.count(old)==1, (path,old,text.count(old))
        text=text.replace(old,new)
    text += sep + tail
    path.write_text(text)
    diff.extend(unified_diff(before.splitlines(True),text.splitlines(True),str(path.name)+" before",str(path.name)+" after"))

sim=vm/"sim_context.go"
before=sim.read_text()
# Apply exactly the previous formal Bulk Copy patch, including the short-buffer guard.
import subprocess
subprocess.run(["patch",str(sim),str(root/"code/source-formal.diff")],check=True)
diff.extend(unified_diff(before.splitlines(True),sim.read_text().splitlines(True),"sim_context.go before", "sim_context.go after"))
change(sim, [
 ('\n "os"',''),
 ('var step53BulkCopy = os.Getenv("CM_STEP53_BULK_COPY") == "1"','var step53BulkCopy = step53GGroup == "G2" || step53GGroup == "G3"'),
 ('import (','import (\n "time"'),
 ('bytes = ec.Marshal()', 'gBegin:=time.Now(); bytes = ec.Marshal(); if g:=step53GCurrent; g!=nil {g.marshalNS=time.Since(gBegin).Nanoseconds()}'),
 ('allocateResult, err := allocateFunc.Call(lengthOfSubject)', 'gAlloc:=time.Now(); allocateResult, err := allocateFunc.Call(lengthOfSubject); if g:=step53GCurrent; g!=nil {g.allocateNS=time.Since(gAlloc).Nanoseconds()}'),
 ('if step53BulkCopy {','gMove:=time.Now(); if step53BulkCopy {'),
 ('exportFunc, err := instance.Exports.GetRawFunction(methodName)','if g:=step53GCurrent; g!=nil {g.moveNS=time.Since(gMove).Nanoseconds()}\n\texportFunc, err := instance.Exports.GetRawFunction(methodName)'),
])
inv=vm/"step53_inventory.go"
change(inv,[
 ('mode := os.Getenv("CM_STEP53_INVENTORY")','mode := ""; if step53GGroup=="G1" || step53GGroup=="G3" {mode="P0"}'),
 ('depthSamples                                                [33]atomic.Int64', 'depthSamples                                                [33]atomic.Int64\n delivered, createFailures, gDepthMin, gDepthMax atomic.Int64'),
 ('return i, nil','i.gDepthMin.Store(4); step53GInventory.Store(i)\n\treturn i, nil'),
 ('i.failed.Store(&err)','i.createFailures.Add(1); i.failed.Store(&err)'),
 ('i.ready <- instance','i.ready <- instance\n\t\ti.delivered.Add(1); i.recordDepthG()'),
 ('i.slots <- struct{}{}\n\ti.taken.Add(1)', 'i.slots <- struct{}{}\n\ti.taken.Add(1); i.recordDepthG()\n if g:=step53GCurrent; g!=nil {g.acquired=time.Now()}'),
 ('i.discarded.Add(1)','fmt.Printf("STEP53_G_DISCARD id=%s\\n",instance.id); i.discarded.Add(1)'),
])
more='''
func (i *freshInventory) recordDepthG() {
 d:=int64(len(i.ready))
 for a:=i.gDepthMin.Load(); d<a && !i.gDepthMin.CompareAndSwap(a,d); a=i.gDepthMin.Load() {}
 for a:=i.gDepthMax.Load(); d>a && !i.gDepthMax.CompareAndSwap(a,d); a=i.gDepthMax.Load() {}
}
'''
with inv.open('a') as f:f.write(more)
diff.extend(unified_diff([],more.splitlines(True),"/dev/null","recordDepthG addition"))
change(vm/"vm_pool.go",[
 ('pendingStart *func() error', 'pendingStart *func() error\n gStartupNS *int64'),
 ('startGuest := func() error {','var startupNS int64\n startGuest := func() error {\n startAt:=time.Now(); defer func(){startupNS=time.Since(startAt).Nanoseconds()}()'),
 ('if deferStart { instance.pendingStart=&startGuest }','instance.gStartupNS=&startupNS; if deferStart { instance.pendingStart=&startGuest }'),
])
change(vm/"runtime.go",[
 ('instanceInfo, borrowErr = r.borrowInstance(reuse, createFresh)','gAcquire:=time.Now(); instanceInfo, borrowErr = r.borrowInstance(reuse, createFresh); if g:=step53GCurrent; g!=nil {g.acquireNS=time.Since(gAcquire).Nanoseconds(); if instanceInfo!=nil && instanceInfo.gStartupNS!=nil {g.startNS=*instanceInfo.gStartupNS}; if g.acquired.IsZero(){g.acquired=time.Now()}}'),
 ('defer r.returnInstance(instanceInfo, createFresh)\n\n\tvar sc', 'defer func(){at:=time.Now(); r.returnInstance(instanceInfo,createFresh); if g:=step53GCurrent;g!=nil {g.closeNS=time.Since(at).Nanoseconds()}}()\n\n\tvar sc'),
])
change(tests/"strategy37_fixture_test.go",[
 (' var windowStart time.Time; var windowNS int64',' if step53GGroup!=os.Getenv("STEP53_G_GROUP"){t.Fatal("ELF strategy mismatch")}; expEmit("STEP53_G_GROUP",map[string]interface{}{"group":step53GGroup,"bulk":step53BulkCopy})\n var windowStart time.Time; var windowNS int64; count:=0; traffic:=&gTraffic{}'),
 (' for _,target:=range c.Targets{',' for arrival:=range gTargets(t,c,&count,traffic){\n  target:=arrival.target'),
 ('if windowStart.IsZero(){windowStart=time.Now()};r:=f.run(fmt.Sprint("target-",target.Index),c.Contract,c.Method,target.TxID,target.Params);windowNS=time.Since(windowStart).Nanoseconds();checked(r);result:=string(r.Result.Result)',
  '''if windowStart.IsZero(){windowStart=time.Now()}
  observation:=&gRequestTiming{submitted:arrival.submitted,started:time.Now()}
  step53GCurrent=observation
  r:=f.run(fmt.Sprint("target-",target.Index),c.Contract,c.Method,target.TxID,target.Params)
  observation.finished=time.Now();step53GCurrent=nil
  windowNS=time.Since(windowStart).Nanoseconds();checked(r);result:=string(r.Result.Result)
  if observation.acquired.IsZero(){t.Fatal("missing acquire observation")}
  expEmit("STEP53_G_REQUEST",map[string]interface{}{"index":target.Index,"tx_id":target.TxID,
   "offer_lateness_ns":arrival.submitted.Sub(arrival.due).Nanoseconds(),
   "wait_before_dispatch_ns":observation.started.Sub(observation.submitted).Nanoseconds(),
   "request_acquire_ns":observation.acquired.Sub(observation.submitted).Nanoseconds(),
   "e2e_ns":observation.finished.Sub(observation.submitted).Nanoseconds(),"acquire_ns":observation.acquireNS,
   "start_ns":observation.startNS,"marshal_ns":observation.marshalNS,"allocate_ns":observation.allocateNS,
   "move_ns":observation.moveNS,"close_ns":observation.closeNS})
'''),
 ('"targets":len(c.Targets)', '"targets":count'),
 ('&&!strings.Contains(string(stack),"vmPool).RevertInstance.func"){drained=true','&&!strings.Contains(string(stack),"vmPool).RevertInstance.func")&&!strings.Contains(string(stack),"freshInventory).produce"){drained=true'),
])
for source,dest in [('observe.go',vm/'step53_g_observe.go'),('traffic_test.go',tests/'step53_g_traffic_test.go'),('supply_test.go',tests/'step53_g_supply_test.go')]:
 shutil.copyfile(root/"code"/source,dest)
 diff.extend(unified_diff([],dest.read_text().splitlines(True),"/dev/null",dest.name))
(root/'PATCH.diff').write_text(''.join(diff))
