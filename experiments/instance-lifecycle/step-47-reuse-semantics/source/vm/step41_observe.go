package wasmer
import("os";"sync")
var s41Mu sync.Mutex
var s41Events []map[string]interface{}
func s41Capture(event string, fields map[string]interface{}) bool {
 if os.Getenv("STEP41")!="1" {return false}
 row:=map[string]interface{}{"event":event};for k,v:=range fields{row[k]=v}
 s41Mu.Lock();s41Events=append(s41Events,row);s41Mu.Unlock();return true
}
func s41Drain() []map[string]interface{} {s41Mu.Lock();defer s41Mu.Unlock();r:=s41Events;s41Events=nil;return r}
