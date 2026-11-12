package wasmer

import (
	"fmt"
	"testing"

	commonPb "chainmaker.org/chainmaker/pb-go/v2/common"
)

const (
	baselineV1From = "8acfaca5eeec9f6f7c23c4ffac969b86f27799b0"
	baselineV1To   = "818fac1ac51525aeedf619a9a339b95854930159"
)

func baselineV1Bytes(values map[string]string) map[string][]byte {
	result := make(map[string][]byte, len(values))
	for key, value := range values {
		result[key] = []byte(value)
	}
	return result
}

func baselineV1Parameters(contract, method string, index int) map[string][]byte {
	token := fmt.Sprintf("%d", 100000+index)
	address := fmt.Sprintf("%036x%04x", 0x8acfaca5, index+1)
	phone := fmt.Sprintf("%d", int64(13800000000)+int64(index))
	itinerary := `{"ip":"127.0.0.1","country":"CN","city":"Shanghai","region":"Shanghai"}`
	people := `{"peoples":[{"num":1,"name":"Alice"},{"num":2,"name":"Bob"},{"num":3,"name":"Carol"}]}`
	values := map[string]string{}
	switch contract + "." + method {
	case "bigInput.inputSize":
		values["data"] = "hello"
	case "bigInput.inputSizeMulti":
		values = map[string]string{"part_count": "2", "data0": "aaa", "data1": "bbb"}
	case "erc721.accountTokens", "erc721.balanceOf":
		values["account"] = baselineV1From
	case "erc721.approve":
		values = map[string]string{"to": baselineV1To, "tokenId": token}
	case "erc721.getApproved", "erc721.ownerOf", "erc721.tokenLatestTxInfo", "erc721.tokenMetadata", "erc721.tokenURI":
		values["tokenId"] = "100000"
	case "erc721.mint", "erc721.mint2":
		values = map[string]string{"to": baselineV1From, "tokenId": token, "metadata": "http://chainmaker.org.cn/"}
	case "erc721.setApprovalForAll2":
		values["approvalFrom"] = baselineV1From
	case "erc721.transferFrom":
		values = map[string]string{"from": baselineV1From, "to": baselineV1To, "tokenId": token, "metadata": "http://chainmaker.org.cn/"}
	case "exchange.buyNow":
		values = map[string]string{"from": baselineV1From, "to": baselineV1To, "tokenId": token, "metadata": "http://chainmaker.org.cn/"}
	case "fact.findByFileHash":
		values["file_hash"] = "baseline-file-0"
	case "fact.save", "fact.saveAndFindByFileHash":
		values = map[string]string{"file_hash": fmt.Sprintf("baseline-file-%d", index), "file_name": fmt.Sprintf("file-%d", index), "time": fmt.Sprintf("%d", 1700000000+index)}
	case "identity.addWriteList", "identity.alterAdminAddress", "identity.isApprovedUser", "identity.removeWriteList":
		values["address"] = address
	case "itinerary.queryHistory":
		values = map[string]string{"phone": "13800000000", "itinerary": itinerary}
	case "itinerary.save", "itinerary.saveAndQueryHistory":
		values = map[string]string{"phone": phone, "itinerary": itinerary}
	case "raffle.registRaffle", "raffle.registerAll":
		values = map[string]string{"peoples": people, "level": "1", "timestamp": fmt.Sprintf("%d", 1700000000+index)}
	case "raffle.raffle":
		values = map[string]string{"level": "1", "timestamp": fmt.Sprintf("%d", 1700000000+index)}
	}
	return baselineV1Bytes(values)
}

func baselineV1InvokeSetup(t *testing.T, runtimeInst *RuntimeInstance, contractID *commonPb.Contract,
	wasmBytes []byte, contract, method string, params map[string]string, snapshot SnapshotMock) {
	t.Helper()
	parameters := baselineV1Bytes(params)
	fillingBaseParams(parameters)
	context := prepareTxSimContext(ChainId, BlockVersion, contract, method, parameters, snapshot)
	result, _, _, _, _, _ := runtimeInst.InvokeTime(contractID, method, wasmBytes, parameters, context, 0)
	if result.Code != 0 {
		t.Fatalf("BASELINE_V1_SETUP_FAILED contract=%s method=%s code=%d message=%q result=%q", contract, method, result.Code, result.Message, result.Result)
	}
	snapshot.commit(context.GetTxRWSet(true))
}

func baselineV1Prepare(t *testing.T, runtimeInst *RuntimeInstance, contractID *commonPb.Contract,
	wasmBytes []byte, contract, method string, count int, snapshot SnapshotMock) {
	t.Helper()
	initParams := map[string]string{}
	if contract == "erc721" {
		initParams = map[string]string{"name": "huanletoken", "symbol": "hlt", "tokenURI": "https://chainmaker.org.cn/"}
	}
	// The stock TestInvoke has an empty sender. The identity Guest rejects its
	// init_contract under that synthetic identity, so preserve the stock path
	// for identity and classify identity methods from their actual calls.
	if contract != "identity" {
		baselineV1InvokeSetup(t, runtimeInst, contractID, wasmBytes, contract, "init_contract", initParams, snapshot)
	}
	setup := func(setupMethod string, params map[string]string) {
		baselineV1InvokeSetup(t, runtimeInst, contractID, wasmBytes, contract, setupMethod, params, snapshot)
	}
	switch contract + "." + method {
	case "erc721.accountTokens", "erc721.balanceOf", "erc721.ownerOf", "erc721.tokenLatestTxInfo", "erc721.tokenMetadata", "erc721.tokenURI":
		setup("mint", map[string]string{"to": baselineV1From, "tokenId": "100000", "metadata": "http://chainmaker.org.cn/"})
	case "erc721.getApproved":
		setup("mint", map[string]string{"to": baselineV1From, "tokenId": "100000", "metadata": "http://chainmaker.org.cn/"})
	case "erc721.approve", "erc721.transferFrom":
		for index := 0; index < count; index++ {
			setup("mint", map[string]string{"to": baselineV1From, "tokenId": fmt.Sprintf("%d", 100000+index), "metadata": "http://chainmaker.org.cn/"})
		}
	case "fact.findByFileHash":
		setup("save", map[string]string{"file_hash": "baseline-file-0", "file_name": "file-0", "time": "1700000000"})
	case "identity.isApprovedUser", "identity.removeWriteList":
		for index := 0; index < count; index++ {
			address := fmt.Sprintf("%036x%04x", 0x8acfaca5, index+1)
			setup("addWriteList", map[string]string{"address": address})
		}
	case "itinerary.queryHistory":
		setup("save", map[string]string{"phone": "13800000000", "itinerary": `{"ip":"127.0.0.1","country":"CN","city":"Shanghai","region":"Shanghai"}`})
	case "raffle.query", "raffle.raffle":
		setup("registerAll", map[string]string{"peoples": `{"peoples":[{"num":1,"name":"Alice"},{"num":2,"name":"Bob"},{"num":3,"name":"Carol"}]}`})
	}
}
