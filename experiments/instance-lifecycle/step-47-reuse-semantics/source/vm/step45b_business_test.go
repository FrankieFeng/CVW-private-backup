package wasmer
import("encoding/json";"strings";"testing";"syscall";historypb "chainmaker.org/chainmaker/pb-go/v2/store")
func cloneHistory45B(in map[string][]*historypb.KeyModification)map[string][]*historypb.KeyModification{out:=map[string][]*historypb.KeyModification{};for k,v:=range in{out[k]=append([]*historypb.KeyModification(nil),v...)};return out}
func usage45B(r syscall.Rusage)int64{return r.Utime.Sec*1000000000+r.Utime.Usec*1000+r.Stime.Sec*1000000000+r.Stime.Usec*1000}
func s45bBusiness(t *testing.T,f *s21cFixture,c e38Case,r *s21cReceipt) {
 t.Helper();s41Mu.Lock();es:=[]map[string]interface{}{};for _,e:=range s41Events{if e["event"]=="invoke_end"&&e["tx_id"]==r.TxID{es=append(es,e)}};s41Mu.Unlock();if len(es)!=1+c.ExpectedChildren{t.Fatalf("root/child invoke count %d expected%d",len(es),1+c.ExpectedChildren)};for _,e:=range es{if e["code"]!=uint32(0){t.Fatal("child execution failed")};for _,field:=range []string{"store_new_ns","wasi_finalize_ns","wasi_imports_ns","host_imports_ns"}{if _,ok:=e[field];ok{t.Fatal("S45_DETAIL must be0")}}};if r.Status!=0 || r.Result.Code!=0 {t.Fatalf("real business failed method=%s result=%+v",c.Method,r.Result)}
 result:=string(r.Result.Result)
 if c.Expected!="" && c.Contract!="compute" && result!=c.Expected {t.Fatalf("unexpected real result got=%q want=%q",result,c.Expected)}
 
 switch c.Kind {
 case "caller_address": var a []string;if json.Unmarshal([]byte(f.state("identity","identity","adminAddress")),&a)!=nil||len(a)!=1||!strings.Contains(result,a[0]){t.Fatal("real caller/address child result")}
 case "erc_mint": if f.state("erc721","tokenIds",c.Params["tokenId"])!=c.Params["to"]{t.Fatal("actual mint owner")}
 case "fact": if f.state("fact","fact_bytes",c.Params["file_hash"])==""{t.Fatal("real fact state")}

 case "io": if len(r.RWSet.TxWrites)!=100 {t.Fatal("ioHeavy default100 writes not executed")}; for _,w:=range r.RWSet.TxWrites {if len(w.Value)!=256 {t.Fatal("io payload size changed")}}
 case "identity_add": if f.state("identity","identity",c.Params["address"])!="1" {t.Fatal("identity whitelist state missing")}
 case "identity_remove": if f.state("identity","identity",c.Params["address"])!="" {t.Fatal("whitelist deletion failed")}
 case "identity_admin": var a []string;if json.Unmarshal([]byte(f.state("identity","identity","adminAddress")),&a)!=nil || len(a)!=1 || a[0]!=c.Params["address"] {t.Fatal("admin ledger failed")}
 case "identity_address": var a []string;if json.Unmarshal([]byte(f.state("identity","identity","adminAddress")),&a)!=nil || len(a)!=1 || result!=a[0] {t.Fatal("independent derived sender address mismatch")}
 case "itinerary_save": if f.state("itinerary",c.Params["phone"],"")!=c.Params["itinerary"] {t.Fatal("itinerary write mismatch")}; var a map[string]interface{};if json.Unmarshal(r.Result.Result,&a)!=nil || a["code"]!=float64(200) {t.Fatal("itinerary result JSON")}
 case "itinerary_history": var a map[string]interface{};if json.Unmarshal(r.Result.Result,&a)!=nil || a["code"]!=float64(200) || !strings.Contains(result,"CN-Shanghai-Shanghai") {t.Fatal("real history rows not returned")};if len(f.snapshot.store.history)==0 {t.Fatal("history derived from real RWSet absent")}
 case "raffle_register": if f.state("raffle","peoples","")!=c.Params["peoples"] {t.Fatal("raffle register ledger")}
 case "raffle_draw": var ps struct { Peoples []struct{ Num int; Name string } `json:"peoples"` };if json.Unmarshal([]byte(f.state("raffle","peoples","")),&ps)!=nil || len(ps.Peoples)!=2 {t.Fatal("actual winner removal not committed")}
 case "fact_save": if f.state("fact","fact_bytes",c.Params["file_hash"])=="" {t.Fatal("fact save write")}
 case "fact_find": var a map[string]interface{};if json.Unmarshal(r.Result.Result,&a)!=nil || a["fileHash"]!=c.Params["file_hash"] {t.Fatal("fact find real ledger result")}
 case "erc_unapproved": if result!="" {t.Fatal("new minted token is not approved")}
 case "erc_approve": if f.state("erc721","tokenApprove",c.Params["tokenId"])!=c.Params["to"] {t.Fatal("approval write absent")}
 case "erc_transfer": if f.state("erc721","tokenIds",c.Params["tokenId"])!=c.Params["to"] {t.Fatal("owner transfer not committed")}
 case "erc_tokens": if !strings.Contains(result,"1") {t.Fatal("minted token absent")}
 case "erc_latest": if !strings.Contains(result,"tokenLatestTxInfo is ") || !strings.Contains(result,"8acfaca5") {t.Fatal("latest transaction real state missing")}
 case "erc_mint2_partial": if f.state("erc721","tokenIds",c.Params["tokenId"])!="" {t.Fatal("mint2 prototype unexpectedly wrote owner")};if !strings.Contains(result,"mint success") {t.Fatal("mint2 result")}
 }
}
