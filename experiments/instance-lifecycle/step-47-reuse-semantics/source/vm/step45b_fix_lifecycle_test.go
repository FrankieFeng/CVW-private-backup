package wasmer

import (
 "runtime"
 "testing"
 "weak"
)

// Keep weak.Value's temporary strong pointer confined to a separate call.
//go:noinline
func e45bArtifactGone(ref weak.Pointer[e39Artifact]) bool { return ref.Value() == nil }

//go:noinline
func e45bStoppedRuntimeScope(t *testing.T) (*InstancesManager, weak.Pointer[e39Artifact]) {
 f, m := e39bManagerFixture(t)
 defer func(){ if err:=m.StopVM();err!=nil {t.Error(err)} }()
 c, err := f.snapshot.store.GetContractByName("compute")
 if err!=nil { t.Fatal(err) }
 r, err := m.safe.runtime(c, f.snapshot.store.code["compute"])
 if err!=nil {t.Fatal(err)}
 ref := weak.Make(r.(*nodeFreshRuntime).artifact)
 if err=m.StopVM();err!=nil {t.Fatal(err)}
 snap:=m.safe.artifacts.snapshot()
 e39bCheck(t,"fix_registry_detached_while_runtime_pins",snap.Closed&&snap.Entries==0&&snap.Bytes==0,snap)
 runtime.GC()
 alive:=!e45bArtifactGone(ref)
 runtime.KeepAlive(r) // Positive control: deliberate strong Runtime -> Artifact ownership.
 e39bCheck(t,"fix_live_runtime_legitimately_pins_artifact",alive,map[string]interface{}{"explicit_diagnostic_gc":1,"strong_runtime_kept_alive":true})
 return m,ref
}

func TestStep45BFixArtifactReferences(t *testing.T) {
 m, ref := e45bStoppedRuntimeScope(t)
 runtime.GC()
 gone:=e45bArtifactGone(ref)
 runtime.KeepAlive(m)
 e39bCheck(t,"fix_stopped_manager_without_runtime_does_not_pin_artifact",gone,map[string]interface{}{"explicit_diagnostic_gc":1,"runtime_scope_returned":true,"manager_kept_alive":true})
}
