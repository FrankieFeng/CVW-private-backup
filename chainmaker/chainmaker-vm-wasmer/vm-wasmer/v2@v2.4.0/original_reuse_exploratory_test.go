package wasmer

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	logger "chainmaker.org/chainmaker/logger/v2"
	common "chainmaker.org/chainmaker/pb-go/v2/common"
)

type expPoolStat struct {
	Contract       string `json:"contract_pool"`
	Inventory      int    `json:"inventory"`
	CurrentSize    int32  `json:"current_size"`
	GetCount       int32  `json:"get_count"`
	WaitTotalMS    int32  `json:"wait_total_ms"`
	CreateCount    uint64 `json:"create_count"`
	RevertCount    uint64 `json:"revert_count"`
	ReuseReturns   uint64 `json:"reuse_returns"`
	DiscardReturns uint64 `json:"discard_returns"`
}

type expTxRow struct {
	Index      int    `json:"index"`
	TxID       string `json:"tx_id"`
	WallNS     int64  `json:"runcontract_wall_ns"`
	Status     int32  `json:"status"`
	Code       uint32 `json:"code"`
	Gas        uint64 `json:"gas"`
	Result     string `json:"result"`
	ResultSHA  string `json:"result_sha256"`
	Message    string `json:"message"`
	Reads      int    `json:"reads"`
	Writes     int    `json:"writes"`
	Events     int    `json:"events"`
	Successful bool   `json:"successful"`
}

func expEmit(prefix string, value interface{}) {
	b, err := json.Marshal(value)
	if err != nil {
		panic(err)
	}
	fmt.Printf("%s %s\n", prefix, b)
}

func expEnvInt(t *testing.T, name string, min, max int) int {
	t.Helper()
	v, err := strconv.Atoi(os.Getenv(name))
	if err != nil || v < min || v > max {
		t.Fatalf("%s must be in [%d,%d]", name, min, max)
	}
	return v
}

func expPoolSnapshot(m *InstancesManager) []expPoolStat {
	m.m.RLock()
	defer m.m.RUnlock()
	rows := make([]expPoolStat, 0, len(m.instanceMap))
	for name, p := range m.instanceMap {
		rows = append(rows, expPoolStat{
			Contract:       name,
			Inventory:      len(p.instances),
			CurrentSize:    atomic.LoadInt32(&p.currentSize),
			GetCount:       atomic.LoadInt32(&p.useCount),
			WaitTotalMS:    atomic.LoadInt32(&p.totalDelay),
			CreateCount:    atomic.LoadUint64(&p.createCount),
			RevertCount:    atomic.LoadUint64(&p.revertCount),
			ReuseReturns:   atomic.LoadUint64(&p.reuseReturnCount),
			DiscardReturns: atomic.LoadUint64(&p.discardReturnCount),
		})
	}
	sort.Slice(rows, func(i, j int) bool { return rows[i].Contract < rows[j].Contract })
	return rows
}

func expAddress(seed int) string {
	if seed%2 == 0 {
		return "818fac1ac51525aeedf619a9a339b95854930159"
	}
	return "8acfaca5eeec9f6f7c23c4ffac969b86f27799b0"
}

func expInputs(contract, method string, i int) map[string]string {
	from := expAddress(i*2 + 1)
	to := expAddress(i*2 + 2)
	switch contract + "." + method {
	case "erc721.mint":
		return map[string]string{"to": from, "tokenId": fmt.Sprintf("%d", 100000+i), "metadata": fmt.Sprintf("bench-%d", i)}
	case "erc721.setApprovalForAll2":
		return map[string]string{"approvalFrom": from}
	case "erc721.transferFrom":
		return map[string]string{"from": from, "to": to, "tokenId": fmt.Sprintf("%d", 200000+i)}
	case "exchange.buyNow":
		return map[string]string{"from": from, "to": to, "tokenId": fmt.Sprintf("%d", 300000+i), "metadata": fmt.Sprintf("trade-%d", i)}
	case "fact.saveAndFindByFileHash":
		return map[string]string{"file_hash": fmt.Sprintf("isolated_hash_%d", i), "file_name": fmt.Sprintf("file_%d", i), "time": fmt.Sprintf("%d", 1700000000+i)}
	case "identity.addWriteList", "identity.isApprovedUser":
		return map[string]string{"address": from}
	case "raffle.registRaffle":
		return map[string]string{"peoples": `{"peoples":[{"num":1,"name":"alice"},{"num":2,"name":"bob"},{"num":3,"name":"carol"}]}`, "level": "1", "timestamp": fmt.Sprintf("%d", 1700000000+i)}
	case "itinerary.saveAndQueryHistory":
		return map[string]string{"phone": fmt.Sprintf("%d", 13800000000+i), "itinerary": `{"ip":"1.1.1.1","country":"CN","city":"Shenzhen","region":"Guangdong"}`}
	default:
		return map[string]string{}
	}
}

func expRunChecked(t *testing.T, f *s21cFixture, label, contract, method, txID string, input map[string]string) *s21cReceipt {
	t.Helper()
	r := f.run(label, contract, method, txID, input)
	if r.Status != common.TxStatusCode_SUCCESS || r.Result == nil || r.Result.Code != 0 {
		t.Fatalf("setup failed label=%s status=%s result=%+v", label, r.Status.String(), r.Result)
	}
	return r
}

func expInit(t *testing.T, f *s21cFixture, target string) int {
	t.Helper()
	names := []string{target}
	if target == "exchange" {
		names = []string{"identity", "erc721", "exchange"}
	}
	for _, name := range names {
		args := map[string]string{}
		if name == "erc721" {
			args = map[string]string{"name": "huanletoken", "symbol": "hlt", "tokenURI": "https://chainmaker.org.cn/"}
		}
		expRunChecked(t, f, "init-"+name, name, "init_contract", "exp-init-"+name, args)
	}
	return len(names)
}

func expPrepareState(t *testing.T, f *s21cFixture, contract, method string, n int) int {
	t.Helper()
	count := 0
	switch contract + "." + method {
	case "erc721.transferFrom":
		for i := 0; i < n; i++ {
			in := expInputs(contract, method, i)
			expRunChecked(t, f, fmt.Sprintf("setup-mint-%d", i), "erc721", "mint", fmt.Sprintf("exp-setup-mint-%d", i), map[string]string{"to": in["from"], "tokenId": in["tokenId"], "metadata": fmt.Sprintf("setup-%d", i)})
			count++
		}
	case "identity.isApprovedUser":
		for i := 0; i < n; i++ {
			in := expInputs(contract, method, i)
			expRunChecked(t, f, fmt.Sprintf("setup-approve-%d", i), "identity", "addWriteList", fmt.Sprintf("exp-setup-approve-%d", i), in)
			count++
		}
	}
	return count
}

func expPercentile(values []int64, fraction float64) int64 {
	if len(values) == 0 {
		return 0
	}
	copyValues := append([]int64(nil), values...)
	sort.Slice(copyValues, func(i, j int) bool { return copyValues[i] < copyValues[j] })
	index := int(float64(len(copyValues)-1)*fraction + 0.5)
	return copyValues[index]
}

func TestOriginalPoolReuseExploratory(t *testing.T) {
	n := expEnvInt(t, "EXP_N", 1, 100)
	concurrency := expEnvInt(t, "EXP_CONCURRENCY", 1, 8)
	contract, method := os.Getenv("EXP_CONTRACT"), os.Getenv("EXP_METHOD")
	mode := os.Getenv("EXP_MODE")
	allowed := map[string]bool{
		"compute.bigNumCal": true, "compute.hashCal": true, "compute.normalCal": true,
		"erc721.mint": true, "erc721.setApprovalForAll2": true, "erc721.transferFrom": true,
		"exchange.buyNow": true, "fact.saveAndFindByFileHash": true,
		"identity.addWriteList": true, "identity.isApprovedUser": true,
		"raffle.registRaffle": true, "itinerary.saveAndQueryHistory": true,
	}
	if !allowed[contract+"."+method] {
		t.Fatalf("unsupported exploratory case %s.%s", contract, method)
	}

	cfg := logger.DefaultLogConfig()
	if mode == "preflight" {
		cfg.SystemLog.LogLevelDefault = "DEBUG"
	} else {
		cfg.SystemLog.LogLevelDefault = "ERROR"
	}
	cfg.SystemLog.LogInConsole = true
	logger.SetLogConfig(cfg)

	f := s21cPrepare(t, os.Getenv("EXP_MANIFEST"), os.Getenv("EXP_OUTPUT"))
	expEmit("ORIGINAL_REUSE", map[string]interface{}{
		"event": "start", "mode": mode, "contract": contract, "method": method,
		"n": n, "concurrency": concurrency, "manager_type": fmt.Sprintf("%T", f.instances),
		"policy": "original vmPool with only literal true removed", "ledger": "isolated in-memory single-chain VM ledger",
	})
	initCount := expInit(t, f, contract)
	setupCount := expPrepareState(t, f, contract, method, n)
	before := expPoolSnapshot(f.instances)
	expEmit("ORIGINAL_REUSE_POOL", map[string]interface{}{"event": "before_measured", "pools": before})

	receipts := make([]*s21cReceipt, n)
	jobs := make(chan int)
	var workers sync.WaitGroup
	begin := time.Now()
	for worker := 0; worker < concurrency; worker++ {
		workers.Add(1)
		go func() {
			defer workers.Done()
			for i := range jobs {
				receipts[i] = f.run(fmt.Sprintf("measured-%d", i), contract, method, fmt.Sprintf("exp-%s-%s-c%d-%d", contract, method, concurrency, i), expInputs(contract, method, i))
			}
		}()
	}
	for i := 0; i < n; i++ {
		jobs <- i
	}
	close(jobs)
	workers.Wait()
	windowNS := time.Since(begin).Nanoseconds()
	after := expPoolSnapshot(f.instances)

	latencies := make([]int64, 0, n)
	success, failed := 0, 0
	var totalNS int64
	gasMin, gasMax := ^uint64(0), uint64(0)
	for i, r := range receipts {
		row := expTxRow{Index: i}
		if r == nil || r.Result == nil || r.RWSet == nil {
			row.Message = "missing receipt/result/rwset"
			failed++
			expEmit("ORIGINAL_REUSE_TX", row)
			continue
		}
		hash := sha256.Sum256(r.Result.Result)
		row.TxID = r.TxID
		row.WallNS = r.RunContractWallNS
		row.Status = int32(r.Status)
		row.Code = r.Result.Code
		row.Gas = r.Result.GasUsed
		row.Result = string(r.Result.Result)
		row.ResultSHA = hex.EncodeToString(hash[:])
		row.Message = r.Result.Message
		row.Reads = len(r.RWSet.TxReads)
		row.Writes = len(r.RWSet.TxWrites)
		row.Events = len(r.Result.ContractEvent)
		row.Successful = r.Status == common.TxStatusCode_SUCCESS && r.Result.Code == 0
		latencies = append(latencies, row.WallNS)
		totalNS += row.WallNS
		if row.Successful {
			success++
		} else {
			failed++
		}
		if row.Gas < gasMin {
			gasMin = row.Gas
		}
		if row.Gas > gasMax {
			gasMax = row.Gas
		}
		expEmit("ORIGINAL_REUSE_TX", row)
	}
	if gasMin == ^uint64(0) {
		gasMin = 0
	}
	expEmit("ORIGINAL_REUSE_POOL", map[string]interface{}{"event": "after_measured", "pools": after})
	expEmit("ORIGINAL_REUSE", map[string]interface{}{
		"event": "summary", "mode": mode, "contract": contract, "method": method,
		"n": n, "concurrency": concurrency, "init_calls": initCount, "setup_calls": setupCount,
		"success": success, "failed": failed, "window_ns": windowNS,
		"wall_tps": float64(success) / (float64(windowNS) / 1e9),
		"mean_ns":  float64(totalNS) / float64(len(latencies)),
		"p50_ns":   expPercentile(latencies, 0.50), "p95_ns": expPercentile(latencies, 0.95),
		"gas_min": gasMin, "gas_max": gasMax,
	})

	closeBegin := time.Now()
	done := make(chan struct{})
	go func() {
		f.instances.CloseAllVmPool()
		close(done)
	}()
	select {
	case <-done:
		expEmit("ORIGINAL_REUSE", map[string]interface{}{"event": "CloseAllVmPool_returned", "ns": time.Since(closeBegin).Nanoseconds()})
	case <-time.After(2 * time.Second):
		buf := make([]byte, 4<<20)
		count := runtime.Stack(buf, true)
		fmt.Printf("GOROUTINE_DUMP\n%s\n", buf[:count])
		t.Fatal("original CloseAllVmPool blocked")
	}
	deadline := time.After(2 * time.Second)
	ticker := time.NewTicker(20 * time.Millisecond)
	defer ticker.Stop()
	for {
		buf := make([]byte, 4<<20)
		count := runtime.Stack(buf, true)
		stacks := string(buf[:count])
		active := strings.Contains(stacks, "(*vmPool).startRefreshingLoop") ||
			strings.Contains(stacks, "(*vmPool).RevertInstance.func") ||
			strings.Contains(stacks, "(*vmPool).CloseInstance")
		if !active {
			expEmit("ORIGINAL_REUSE", map[string]interface{}{"event": "pool_stack_quiet_observed", "ns": time.Since(closeBegin).Nanoseconds()})
			break
		}
		select {
		case <-ticker.C:
		case <-deadline:
			fmt.Printf("GOROUTINE_DUMP\n%s\n", stacks)
			t.Fatal("original pool background tasks still present after close")
		}
	}
	if failed != 0 {
		t.Fatalf("%d measured calls failed; evidence retained", failed)
	}
}
