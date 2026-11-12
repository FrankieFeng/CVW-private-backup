/*
Copyright (C) 2023 Beijing Advanced Innovation Center for Future Blockchain and Privacy Computing (未来区块链与隐私计算高精尖创新中心). All rights reserved.
SPDX-License-Identifier: Apache-2.0
*/
package parallel

import (
	"bufio"
	logger "chain-performance-test/log"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"time"
)

const (
	proposingBlockMarker    = "proposing block"
	proposingBlockDagEnd    = "------------block dag ends-------------"
	proposingBlockReportDir = "/home/frankie/mygitprojects/.worktrees/cvw-original-pool-reuse-12methods/experiments/instance-lifecycle/cvw-benchmark-baseline-v1/node_harness/log/experimentlog"
	proposingBlockOriginDir = "/home/frankie/mygitprojects/.worktrees/chainmaker-baseline-v1/build/release/chainmaker-v2.4.0_alpha-wx-org1.chainmaker.org/log/"
)

var (
	proposingHeightRe     = regexp.MustCompile(`BlockHeight:\s*(\d+)`)
	proposingTxCountRe    = regexp.MustCompile(`TxCount:\s*(\d+)`)
	proposingTxLineRe     = regexp.MustCompile(`\[\d+\]\s*txId=([a-f0-9]+)`)
	proposerSuccessRe     = regexp.MustCompile(`proposer success \[(\d+)\]\(txs:(\d+)\)`)
	coreCommitBlockRe     = regexp.MustCompile(`commit block \[(\d+)\]\(count:(\d+),hash:([a-f0-9]+)\)`)
)

// ProposingBlockRecord is one parsed proposing block section.
type ProposingBlockRecord struct {
	Node    string
	Height  uint64
	TxCount int
	TxIds   []string
	Text    string
}

// CommitBlockRecord is one core commit block log line.
type CommitBlockRecord struct {
	Node   string
	Height uint64
	TxCount int
	Hash   string
	Line   string
}

// ProposingBlockReportSummary aggregates proposing/commit block statistics.
type ProposingBlockReportSummary struct {
	ProposeRecords []ProposingBlockRecord
	CommitRecords  []CommitBlockRecord
	ProposeCount   int
	CommitCount    int
	TotalProposeTx int
	TotalCommitTx  int
	ByNodePropose  map[string]int
	ByNodeCommit   map[string]int
}

// WriteProposingBlockReport scans all org nodes' system.log and writes a dedicated report file.
func WriteProposingBlockReport() (string, *ProposingBlockReportSummary, error) {
	reportPath := filepath.Join(proposingBlockReportDir,
		"proposing_block_report.log."+time.Now().Format("20060102150405"))
	if err := os.MkdirAll(proposingBlockReportDir, os.ModePerm); err != nil {
		return "", nil, err
	}

	reportFile, err := os.Create(reportPath)
	if err != nil {
		return "", nil, err
	}
	defer reportFile.Close()

	summary := &ProposingBlockReportSummary{
		ByNodePropose: make(map[string]int),
		ByNodeCommit:  make(map[string]int),
	}

	orgNum := Clientslen
	if orgNum <= 0 {
		orgNum = 4
	}

	fmt.Fprintf(reportFile, "===== proposing block report =====\n")
	fmt.Fprintf(reportFile, "generated_at=%s\n\n", time.Now().Format(time.RFC3339))

	for i := 1; i <= orgNum; i++ {
		org := "org" + strconv.Itoa(i)
		srcDir := strings.Replace(proposingBlockOriginDir, "org1", org, 1)
		srcPath, resolveErr := resolveProposingSystemLogPath(srcDir)
		if resolveErr != nil {
			msg := fmt.Sprintf("node=%s error=%v\n", org, resolveErr)
			fmt.Fprint(reportFile, msg)
			logger.Logger.Print(msg)
			continue
		}

		proposes, commits, parseErr := extractProposingAndCommitLogs(srcPath)
		if parseErr != nil {
			msg := fmt.Sprintf("node=%s path=%s parse_error=%v\n", org, srcPath, parseErr)
			fmt.Fprint(reportFile, msg)
			logger.Logger.Print(msg)
		}

		fmt.Fprintf(reportFile, "----- node %s (%s) propose=%d commit=%d -----\n",
			org, srcPath, len(proposes), len(commits))

		for idx, rec := range proposes {
			rec.Node = org
			summary.ProposeRecords = append(summary.ProposeRecords, rec)
			summary.ProposeCount++
			summary.TotalProposeTx += rec.TxCount
			summary.ByNodePropose[org]++
			fmt.Fprintf(reportFile, "=== propose #%d height=%d txCount=%d txIds=%d ===\n%s\n\n",
				idx+1, rec.Height, rec.TxCount, len(rec.TxIds), rec.Text)
		}
		for _, rec := range commits {
			rec.Node = org
			summary.CommitRecords = append(summary.CommitRecords, rec)
			summary.CommitCount++
			summary.TotalCommitTx += rec.TxCount
			summary.ByNodeCommit[org]++
			fmt.Fprintf(reportFile, "commit height=%d txCount=%d hash=%s\n%s\n\n",
				rec.Height, rec.TxCount, rec.Hash, rec.Line)
		}
	}

	sort.Slice(summary.ProposeRecords, func(i, j int) bool {
		if summary.ProposeRecords[i].Height == summary.ProposeRecords[j].Height {
			return summary.ProposeRecords[i].Node < summary.ProposeRecords[j].Node
		}
		return summary.ProposeRecords[i].Height < summary.ProposeRecords[j].Height
	})
	sort.Slice(summary.CommitRecords, func(i, j int) bool {
		if summary.CommitRecords[i].Height == summary.CommitRecords[j].Height {
			return summary.CommitRecords[i].Node < summary.CommitRecords[j].Node
		}
		return summary.CommitRecords[i].Height < summary.CommitRecords[j].Height
	})

	fmt.Fprintf(reportFile, "===== summary =====\n")
	fmt.Fprintf(reportFile, "propose_blocks=%d total_propose_tx=%d\n", summary.ProposeCount, summary.TotalProposeTx)
	fmt.Fprintf(reportFile, "commit_blocks=%d total_commit_tx=%d\n", summary.CommitCount, summary.TotalCommitTx)
	for org, cnt := range summary.ByNodePropose {
		fmt.Fprintf(reportFile, "node=%s propose_blocks=%d\n", org, cnt)
	}
	for org, cnt := range summary.ByNodeCommit {
		fmt.Fprintf(reportFile, "node=%s commit_log_lines=%d\n", org, cnt)
	}
	for _, rec := range summary.ProposeRecords {
		fmt.Fprintf(reportFile, "propose node=%s height=%d txCount=%d txIds=%v\n",
			rec.Node, rec.Height, rec.TxCount, rec.TxIds)
	}
	for _, rec := range summary.CommitRecords {
		fmt.Fprintf(reportFile, "commit node=%s height=%d txCount=%d hash=%s\n",
			rec.Node, rec.Height, rec.TxCount, rec.Hash)
	}

	msg := fmt.Sprintf("出块报告: propose %d 块(%d tx), commit %d 条 -> %s",
		summary.ProposeCount, summary.TotalProposeTx, summary.CommitCount, reportPath)
	fmt.Println(msg)
	logger.Logger.Println(msg)
	return reportPath, summary, nil
}

func resolveProposingSystemLogPath(logDir string) (string, error) {
	hourFile := filepath.Join(logDir, "system.log."+time.Now().Format("2006010215"))
	if _, err := os.Stat(hourFile); err == nil {
		return hourFile, nil
	}
	matches, err := filepath.Glob(filepath.Join(logDir, "system.log.*"))
	if err != nil {
		return "", err
	}
	if len(matches) == 0 {
		return "", fmt.Errorf("目录 %s 下未找到 system.log.*", logDir)
	}
	sort.Strings(matches)
	return matches[len(matches)-1], nil
}

func extractProposingAndCommitLogs(logPath string) ([]ProposingBlockRecord, []CommitBlockRecord, error) {
	file, err := os.Open(logPath)
	if err != nil {
		return nil, nil, err
	}
	defer file.Close()

	var (
		proposes   []ProposingBlockRecord
		commits    []CommitBlockRecord
		collecting bool
		current    strings.Builder
	)

	flushPropose := func() {
		if current.Len() == 0 {
			collecting = false
			return
		}
		text := strings.TrimSpace(current.String())
		if text != "" {
			proposes = append(proposes, parseProposingBlockText(text))
		}
		current.Reset()
		collecting = false
	}

	scanner := bufio.NewScanner(file)
	buf := make([]byte, 0, 1024*1024)
	scanner.Buffer(buf, 10*1024*1024)
	for scanner.Scan() {
		line := scanner.Text()

		if m := coreCommitBlockRe.FindStringSubmatch(line); len(m) > 3 {
			height, _ := strconv.ParseUint(m[1], 10, 64)
			txCount, _ := strconv.Atoi(m[2])
			commits = append(commits, CommitBlockRecord{
				Height:  height,
				TxCount: txCount,
				Hash:    m[3],
				Line:    strings.TrimSpace(stripProposingLogPrefix(line)),
			})
		}

		if strings.Contains(line, proposingBlockMarker) {
			if collecting {
				flushPropose()
			}
			collecting = true
			current.WriteString(stripProposingLogPrefix(line))
			current.WriteByte('\n')
			continue
		}

		if collecting {
			if isProposingBlockContinuation(line) {
				current.WriteString(stripProposingLogPrefix(line))
				current.WriteByte('\n')
			}
			if strings.Contains(line, proposingBlockDagEnd) {
				flushPropose()
			}
		}
	}
	if collecting {
		flushPropose()
	}
	if err := scanner.Err(); err != nil {
		return proposes, commits, err
	}
	if len(proposes) == 0 && len(commits) == 0 {
		return proposes, commits, fmt.Errorf("未找到 proposing block 或 commit block 日志")
	}
	return proposes, commits, nil
}

func isProposingBlockContinuation(line string) bool {
	trimmed := strings.TrimSpace(stripProposingLogPrefix(line))
	if trimmed == "" {
		return false
	}
	if strings.Contains(trimmed, proposingBlockMarker) {
		return true
	}
	prefixes := []string{
		"-------------------block begins",
		"------------block signed part ends",
		"------------block unsigned part ends",
		"------------block txs begins",
		"------------block txs ends",
		"------------block dag begins",
		proposingBlockDagEnd,
		"ChainId:",
		"BlockHeight:",
		"PreBlockHash:",
		"PreConfHeight:",
		"BlockVersion:",
		"DagHash:",
		"RwSetRoot:",
		"TxRoot:",
		"BlockTimestamp:",
		"Proposer:",
		"ConsensusArgs:",
		"TxCount:",
		"BlockHash:",
		"Signature:",
		"vertex[",
	}
	for _, p := range prefixes {
		if strings.HasPrefix(trimmed, p) {
			return true
		}
	}
	if strings.HasPrefix(trimmed, "[") && strings.Contains(trimmed, "txId=") {
		return true
	}
	if proposerSuccessRe.MatchString(trimmed) {
		return true
	}
	return false
}

func parseProposingBlockText(text string) ProposingBlockRecord {
	rec := ProposingBlockRecord{Text: text}
	if m := proposingHeightRe.FindStringSubmatch(text); len(m) > 1 {
		rec.Height, _ = strconv.ParseUint(m[1], 10, 64)
	}
	if m := proposingTxCountRe.FindStringSubmatch(text); len(m) > 1 {
		rec.TxCount, _ = strconv.Atoi(m[1])
	}
	for _, m := range proposingTxLineRe.FindAllStringSubmatch(text, -1) {
		if len(m) > 1 {
			rec.TxIds = append(rec.TxIds, m[1])
		}
	}
	if rec.TxCount == 0 {
		rec.TxCount = len(rec.TxIds)
	}
	return rec
}

func stripProposingLogPrefix(line string) string {
	for {
		start := strings.Index(line, "\x1b[")
		if start < 0 {
			break
		}
		end := strings.Index(line[start:], "m")
		if end < 0 {
			break
		}
		line = line[:start] + line[start+end+1:]
	}
	if idx := strings.Index(line, proposingBlockMarker); idx >= 0 {
		return strings.TrimSpace(line[idx:])
	}
	for _, marker := range []string{
		"ChainId:", "BlockHeight:", "PreBlockHash:", "BlockHash:", "TxCount:",
		"------------", "-------------------", "vertex[", "commit block [",
	} {
		if idx := strings.Index(line, marker); idx >= 0 {
			return strings.TrimSpace(line[idx:])
		}
	}
	if idx := strings.Index(line, "[0] txId="); idx >= 0 {
		return strings.TrimSpace(line[idx:])
	}
	if m := proposerSuccessRe.FindString(line); m != "" {
		return m
	}
	return strings.TrimSpace(line)
}
