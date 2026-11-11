package wasmer

// Prepared REAL cross-contract fixture. Compilation only in Step21C.
// All guest entry tests unconditionally skip until the separate Step21B safety decision.
import (
	"bytes"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/sha256"
	"crypto/x509"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"sync"
	"testing"
	"time"

	"chainmaker.org/chainmaker/chainconf/v2"
	cmcert "chainmaker.org/chainmaker/common/v2/cert"
	cmcrypto "chainmaker.org/chainmaker/common/v2/crypto"
	"chainmaker.org/chainmaker/common/v2/crypto/asym"
	logger "chainmaker.org/chainmaker/logger/v2"
	ac "chainmaker.org/chainmaker/pb-go/v2/accesscontrol"
	common "chainmaker.org/chainmaker/pb-go/v2/common"
	config "chainmaker.org/chainmaker/pb-go/v2/config"
	historypb "chainmaker.org/chainmaker/pb-go/v2/store"
	"chainmaker.org/chainmaker/pb-go/v2/syscontract"
	"chainmaker.org/chainmaker/protocol/v2"
	"chainmaker.org/chainmaker/vm/v2"
)

// Configuration is versioned separately from any executed performance data.
type s21cArtifact struct{ Contract, Path, SHA256 string }
type s21cManifest struct {
	Artifacts                []s21cArtifact
	InputsFile, InputsSHA256 string
}
type s21cCall struct {
	ID                int     `json:"id"`
	Depth             int     `json:"depth"`
	Contract          string  `json:"contract"`
	Method            string  `json:"method"`
	TxID              string  `json:"tx_id"`
	BeginNS           int64   `json:"begin_ns"`
	EndNS             int64   `json:"end_ns"`
	InvokeSeconds     float64 `json:"invoke_seconds_inclusive"`
	CallMethodSeconds float64 `json:"callmethod_seconds_nested"`
	GasUsed           uint64  `json:"gas_used_actual"`
	Code              uint32  `json:"code"`
	Result            string  `json:"result"`
	Message           string  `json:"message"`
}

type s21cStore struct {
	protocol.BlockchainStore // unexpected/unimplemented node methods fail, never fabricate success
	contracts                map[string]*common.Contract
	code                     map[string][]byte
	cfg                      *config.ChainConfig
	snapshot                 *s21cSnapshot
	history                  map[string][]*historypb.KeyModification
}

type s21cHistoryIterator struct {
	items []*historypb.KeyModification
	index int
}

func (i *s21cHistoryIterator) Next() bool { return i.index < len(i.items) }
func (i *s21cHistoryIterator) Value() (*historypb.KeyModification, error) {
	if i.index >= len(i.items) {
		return nil, errors.New("history iterator exhausted")
	}
	v := i.items[i.index]
	i.index++
	clone := *v
	clone.Value = append([]byte(nil), v.Value...)
	return &clone, nil
}
func (i *s21cHistoryIterator) Release() {}

func (s *s21cStore) GetContractByName(name string) (*common.Contract, error) {
	c, ok := s.contracts[name]
	if !ok {
		return nil, fmt.Errorf("unregistered contract %s", name)
	}
	b, e := c.Marshal()
	if e != nil {
		return nil, e
	}
	clone := &common.Contract{}
	e = clone.Unmarshal(b)
	return clone, e
}
func (s *s21cStore) GetContractBytecode(name string) ([]byte, error) {
	b, ok := s.code[name]
	if !ok {
		return nil, fmt.Errorf("unregistered code %s", name)
	}
	return append([]byte(nil), b...), nil
}
func (s *s21cStore) GetLastChainConfig() (*config.ChainConfig, error) { return s.cfg, nil }
func (s *s21cStore) GetHistoryForKey(contractName string, key []byte) (protocol.KeyHistoryIterator, error) {
	s.snapshot.mu.RLock()
	defer s.snapshot.mu.RUnlock()
	source := s.history[contractName+"\x00"+string(key)]
	items := make([]*historypb.KeyModification, 0, len(source))
	for _, v := range source {
		clone := *v
		clone.Value = append([]byte(nil), v.Value...)
		items = append(items, &clone)
	}
	return &s21cHistoryIterator{items: items}, nil
}

type s21cSnapshot struct {
	SnapshotMock // only unused APIs retain explicit panic; GetKey/config/store below are real
	store        *s21cStore
	ledger       map[string]map[string][]byte
	mu           sync.RWMutex
}

func (s *s21cSnapshot) GetBlockchainStore() protocol.BlockchainStore { return s.store }
func (s *s21cSnapshot) GetLastChainConfig() *config.ChainConfig      { return s.store.cfg }
func (s *s21cSnapshot) GetBlockHeight() uint64                       { return 111 }
func (s *s21cSnapshot) GetKey(_ int, name string, key []byte) ([]byte, error) {
	s.mu.RLock()
	defer s.mu.RUnlock()
	return append([]byte(nil), s.ledger[name][string(key)]...), nil
}
func (s *s21cSnapshot) hash() string {
	s.mu.RLock()
	defer s.mu.RUnlock()
	b, _ := json.Marshal(s.ledger)
	h := sha256.Sum256(b)
	return hex.EncodeToString(h[:])
}
func (s *s21cSnapshot) commit(rw *common.TxRWSet) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.store.history == nil {
		s.store.history = map[string][]*historypb.KeyModification{}
	}
	for _, w := range rw.TxWrites {
		hk := w.ContractName + "\x00" + string(w.Key)
		s.store.history[hk] = append(s.store.history[hk], &historypb.KeyModification{TxId: rw.TxId, Value: append([]byte(nil), w.Value...), IsDelete: w.Value == nil, BlockHeight: 111, Timestamp: 1700000000})
		if s.ledger[w.ContractName] == nil {
			s.ledger[w.ContractName] = map[string][]byte{}
		}
		if w.Value == nil {
			delete(s.ledger[w.ContractName], string(w.Key))
		} else {
			s.ledger[w.ContractName][string(w.Key)] = append([]byte(nil), w.Value...)
		}
	}
}

// Restricted public identity fixture, NOT a node authentication substitute.
// NewMember validates the configured key and derives its UID; no business result is returned here.
type s21cMember struct {
	member *ac.Member
	pk     cmcrypto.PublicKey
	uid    string
}

func (m *s21cMember) GetMemberId() string            { return m.uid }
func (m *s21cMember) GetOrgId() string               { return m.member.OrgId }
func (m *s21cMember) GetRole() protocol.Role         { return protocol.Role("CLIENT") }
func (m *s21cMember) GetUid() string                 { return m.uid }
func (m *s21cMember) GetPk() cmcrypto.PublicKey      { return m.pk }
func (m *s21cMember) GetMember() (*ac.Member, error) { return m.member, nil }
func (m *s21cMember) Verify(_ string, _ []byte, _ []byte) error {
	return errors.New("Step21C fixture does not authenticate node transaction signatures")
}

type s21cAC struct {
	protocol.AccessControlProvider
	member *s21cMember
}

func (a *s21cAC) GetHashAlg() string { return "SHA256" }
func (a *s21cAC) NewMember(m *ac.Member) (protocol.Member, error) {
	if m == nil || m.MemberType != ac.MemberType_PUBLIC_KEY || m.OrgId != a.member.member.OrgId || !bytes.Equal(m.MemberInfo, a.member.member.MemberInfo) {
		return nil, errors.New("identity not registered in Step21C fixture")
	}
	return a.member, nil
}
func (a *s21cAC) VerifyTxPrincipal(_ *common.Transaction, _ string, _ uint32) (bool, error) {
	return false, errors.New("node ACL policy verification is outside this BlockVersion=1 VM fixture")
}

type s21cFixture struct {
	t         *testing.T
	snapshot  *s21cSnapshot
	manager   protocol.VmManager
	instances *InstancesManager
	member    *s21cMember
	calls     []s21cCall
	nextID    int
	output    string
}

func s21cEmit(row interface{}) {
	b, e := json.Marshal(row)
	if e != nil {
		panic(e)
	}
	fmt.Printf("STEP21C %s\n", b)
}

func s21cPrepare(t *testing.T, manifestPath, output string) *s21cFixture {
	t.Helper()
	// The node normally initializes this protocol limit from chain configuration.
	// This standalone VM process uses the protocol's declared 10 MiB default.
	protocol.ParametersValueMaxLength = protocol.DefaultParametersValueMaxSize * 1024 * 1024
	data, e := os.ReadFile(manifestPath)
	if e != nil {
		t.Fatal(e)
	}
	var manifest s21cManifest
	if e = json.Unmarshal(data, &manifest); e != nil {
		t.Fatal(e)
	}
	// Public P-256 generator point. No private key, signing material or certificate is generated/written.
	curve := elliptic.P256()
	der, e := x509.MarshalPKIXPublicKey(&ecdsa.PublicKey{Curve: curve, X: curve.Params().Gx, Y: curve.Params().Gy})
	if e != nil {
		t.Fatal(e)
	}
	pubPEM := pem.EncodeToMemory(&pem.Block{Type: "PUBLIC KEY", Bytes: der})
	pk, e := asym.PublicKeyFromPEM(pubPEM)
	if e != nil {
		t.Fatal(e)
	}
	ski, e := cmcert.ComputeSKI(cmcrypto.HASH_TYPE_SHA256, pk.ToStandardKey())
	if e != nil {
		t.Fatal(e)
	}
	member := &s21cMember{member: &ac.Member{OrgId: "step21c-fixture-org", MemberType: ac.MemberType_PUBLIC_KEY, MemberInfo: pubPEM}, pk: pk, uid: hex.EncodeToString(ski)}
	cfg := &config.ChainConfig{ChainId: ChainId, Contract: &config.ContractConfig{EnableSqlSupport: false}, Vm: &config.Vm{AddrType: config.AddrType_ETHEREUM}, Crypto: &config.CryptoConfig{Hash: "SHA256"}}
	store := &s21cStore{contracts: map[string]*common.Contract{}, code: map[string][]byte{}, cfg: cfg}
	for _, a := range manifest.Artifacts {
		b, err := os.ReadFile(a.Path)
		if err != nil {
			t.Fatal(err)
		}
		h := sha256.Sum256(b)
		if hex.EncodeToString(h[:]) != a.SHA256 {
			t.Fatal("changed WASM " + a.Contract)
		}
		if a.Contract != "fact" && a.Contract != "compute" && a.Contract != "exchange" && a.Contract != "identity" && a.Contract != "erc721" && a.Contract != "bigInput" && a.Contract != "itinerary" && a.Contract != "raffle" {
			t.Fatal("unexpected registered contract")
		}
		store.code[a.Contract] = b
		store.contracts[a.Contract] = &common.Contract{Name: a.Contract, Version: "1.0.0", RuntimeType: common.RuntimeType_WASMER, Status: common.ContractStatus_NORMAL, Creator: &ac.MemberFull{OrgId: member.member.OrgId, MemberType: ac.MemberType_PUBLIC_KEY, MemberInfo: pubPEM, MemberId: member.uid, Role: "CLIENT", Uid: member.uid}}
	}
	if len(store.contracts) < 1 || len(store.contracts) > 8 {
		t.Fatal("one to eight actual WASM contracts required")
	}
	snap := &s21cSnapshot{store: store, ledger: map[string]map[string][]byte{}}
	store.snapshot = snap
	cfgBytes, e := cfg.Marshal()
	if e != nil {
		t.Fatal(e)
	}
	// Configuration state is supplied as node context, not a fabricated business write.
	snap.ledger[syscontract.SystemContract_CHAIN_CONFIG.String()] = map[string][]byte{syscontract.SystemContract_CHAIN_CONFIG.String(): cfgBytes}
	base := NewInstancesManager(ChainId)
	f := &s21cFixture{t: t, snapshot: snap, instances: base, member: member, output: output}
	observed := base
	f.manager = vm.NewVmManager(map[common.RuntimeType]protocol.VmInstancesManager{common.RuntimeType_WASMER: observed}, "", &s21cAC{member: member}, nil, &chainconf.ChainConf{ChainConf: cfg}, logger.GetLogger("step21c-real-fixture"))
	return f
}

type s21cReceipt struct {
	Label             string                 `json:"label"`
	TxID              string                 `json:"tx_id"`
	Contract          string                 `json:"contract"`
	Method            string                 `json:"method"`
	Input             map[string]string      `json:"business_input"`
	BeforeHash        string                 `json:"before_hash"`
	AfterHash         string                 `json:"after_hash"`
	RunContractWallNS int64                  `json:"runcontract_wall_ns_not_primary_metric"`
	Status            common.TxStatusCode    `json:"status"`
	Result            *common.ContractResult `json:"actual_result"`
	RWSet             *common.TxRWSet        `json:"actual_rwset"`
	Calls             []s21cCall             `json:"inclusive_call_records_do_not_sum"`
}

func (f *s21cFixture) run(label, contract, method, txID string, input map[string]string) *s21cReceipt {
	t := f.t
	t.Helper()
	meta, e := f.snapshot.store.GetContractByName(contract)
	if e != nil {
		t.Fatal(e)
	}
	code, e := f.snapshot.store.GetContractBytecode(contract)
	if e != nil {
		t.Fatal(e)
	}
	params := map[string][]byte{}
	kv := []*common.KeyValuePair{}
	keys := make([]string, 0, len(input))
	for k := range input {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	for _, k := range keys {
		params[k] = []byte(input[k])
		kv = append(kv, &common.KeyValuePair{Key: k, Value: []byte(input[k])})
	}
	tx := &common.Transaction{Payload: &common.Payload{ChainId: ChainId, TxType: common.TxType_INVOKE_CONTRACT, TxId: txID, Timestamp: 1700000000, ContractName: contract, Method: method, Parameters: kv}, Sender: &common.EndorsementEntry{Signer: f.member.member}}
	ctx := vm.NewTxSimContext(f.manager, f.snapshot, tx, BlockVersion, logger.GetLogger("step21c-real-fixture"))
	before := ""
	if os.Getenv("EXP_SKIP_HASH") != "1" {
		before = f.snapshot.hash()
	}
	begin := time.Now()
	result, _, status := f.manager.RunContract(meta, method, code, params, ctx, 0, common.TxType_INVOKE_CONTRACT)
	wall := time.Since(begin).Nanoseconds()
	rw := ctx.GetTxRWSet(result.Code == 0 && status == common.TxStatusCode_SUCCESS)
	if result.Code == 0 && status == common.TxStatusCode_SUCCESS {
		f.snapshot.commit(rw)
	}
	after := ""
	if os.Getenv("EXP_SKIP_HASH") != "1" {
		after = f.snapshot.hash()
	}
	r := &s21cReceipt{Label: label, TxID: txID, Contract: contract, Method: method, Input: input, BeforeHash: before, AfterHash: after, RunContractWallNS: wall, Status: status, Result: result, RWSet: rw, Calls: append([]s21cCall(nil), f.calls...)}
	if os.Getenv("STEP41") == "1" {
		return r
	}
	b, e := json.MarshalIndent(r, "", "  ")
	if e != nil {
		t.Fatal(e)
	}
	if e = os.MkdirAll(f.output, 0755); e != nil {
		t.Fatal(e)
	}
	if e = os.WriteFile(filepath.Join(f.output, label+".json"), append(b, '\n'), 0644); e != nil {
		t.Fatal(e)
	}
	return r
}
func (f *s21cFixture) state(contract, key, field string) string {
	f.snapshot.mu.RLock()
	defer f.snapshot.mu.RUnlock()
	return string(f.snapshot.ledger[contract][string(protocol.GetKeyStr(key, field))])
}
