#!/usr/bin/env bash
set -u -o pipefail

harness=/home/frankie/mygitprojects/.worktrees/cvw-original-pool-reuse-12methods/experiments/instance-lifecycle/cvw-benchmark-baseline-v1/node_harness
experiment_root=/home/frankie/mygitprojects/.worktrees/cvw-original-pool-reuse-12methods/experiments/instance-lifecycle/cvw-benchmark-baseline-v1
chainmaker_root=/home/frankie/mygitprojects/.worktrees/chainmaker-baseline-v1
release_root=${chainmaker_root}/build/release
tps_binary=/tmp/tps-test-baseline-v1

methods=(
  "erc721|setApprovalForAll2|erc721|BASE-R|0"
  "erc721|setApprovalForAll2|erc721|BASE-F|1"
  "erc721|transferFrom|erc721|BASE-R|0"
  "erc721|transferFrom|erc721|BASE-F|1"
  "exchange|buyNow|exchange|BASE-R|0"
  "exchange|buyNow|exchange|BASE-F|1"
  "fact|saveAndFindByFileHash|fact|BASE-R|0"
  "fact|saveAndFindByFileHash|fact|BASE-F|1"
  "identity|addWriteList|identity|BASE-R|0"
  "identity|addWriteList|identity|BASE-F|1"
  "identity|isApprovedUser|identity|BASE-R|0"
  "identity|isApprovedUser|identity|BASE-F|1"
  "raffle|registRaffle|raffle|BASE-R|0"
  "raffle|registRaffle|raffle|BASE-F|1"
  "itinerary|saveAndQueryHistory|itinerary|BASE-R|0"
  "itinerary|saveAndQueryHistory|itinerary|BASE-F|1"
)

isolated_pids() {
  local pid_dir exe
  for pid_dir in /proc/[0-9]*; do
    exe=$(readlink -f "${pid_dir}/exe" 2>/dev/null || true)
    case "${exe}" in
      "${release_root}"/*/bin/chainmaker) echo "${pid_dir##*/}" ;;
    esac
  done
}

archive_pre_run_environment() {
  local out=$1 expected=$2 pid exe
  : > "${out}/pre_run_processes.tsv"
  for pid in $(isolated_pids); do
    exe=$(readlink -f "/proc/${pid}/exe")
    printf '%s\t%s\n' "${pid}" "${exe}" >> "${out}/pre_run_processes.tsv"
    tr '\0' '\n' < "/proc/${pid}/environ" > "${out}/pre-run-pid-${pid}.environ"
    if ! grep -qx "CM_WASMER_FORCE_NO_REUSE=${expected}" "${out}/pre-run-pid-${pid}.environ"; then
      return 1
    fi
  done
  test "$(wc -l < "${out}/pre_run_processes.tsv")" -eq 4
}

monitor_resources() {
  local out=$1 run_id=$2 mode=$3 method_name=$4 pid rss threads reason
  printf 'timestamp,pid,rss_kib,threads\n' > "${out}/resource_trace.csv"
  while true; do
    reason=''
    for pid in $(isolated_pids); do
      rss=$(awk '/VmRSS:/ {print $2}' "/proc/${pid}/status" 2>/dev/null || true)
      threads=$(awk '/Threads:/ {print $2}' "/proc/${pid}/status" 2>/dev/null || true)
      printf '%s,%s,%s,%s\n' "$(date --iso-8601=seconds)" "${pid}" "${rss:-0}" "${threads:-0}" >> "${out}/resource_trace.csv"
      if test "${rss:-0}" -gt 4194304; then
        reason="RSS_LIMIT_EXCEEDED pid=${pid} rss_kib=${rss}"
      fi
    done
    if test ! -f "${out}/archive_context.txt" && test "$(isolated_pids | wc -l)" -lt 4; then
      reason='NODE_PROCESS_EXITED'
    fi
    if test -n "${reason}"; then
      printf '%s\n' "${reason}" > "${out}/watchdog_termination.txt"
      if test ! -f "${out}/archive_context.txt"; then
        BASELINE_NODE_RUN_ID="${run_id}" BASELINE_NODE_MODE="${mode}" BASELINE_NODE_METHOD="${method_name}" "${harness}/archive_node_run.sh" || true
      fi
      for tps_pid in $(pgrep -f '^/tmp/tps-test-baseline-v1 ' || true); do kill -TERM "${tps_pid}" || true; done
      for node_pid in $(isolated_pids); do kill -TERM "${node_pid}" || true; done
      return
    fi
    sleep 1
  done
}

all_nodes_started() {
  local i node
  for i in 1 2 3 4; do
    node=${release_root}/chainmaker-v2.4.0_alpha-wx-org${i}.chainmaker.org
    if ! grep -hFq '[Core] start blockchain[chain1] success' "${node}"/log/system.log* 2>/dev/null; then
      return 1
    fi
  done
}

for entry in "${methods[@]}"; do
  IFS='|' read -r contract method file_name mode force_no_reuse <<< "${entry}"
  slug=$(printf '%s-%s-%s' "${mode}" "${contract}" "${method}" | tr '[:upper:].' '[:lower:]-')
  run_id=${slug}-20261112-retry2
  out=${experiment_root}/NODE_RAW_LOGS/${run_id}
  mkdir -p "${out}"

  printf '%s\n' "START ${run_id}" | tee "${out}/runner_status.log"
  "${chainmaker_root}/scripts/cluster_quick_stop.sh" clean >> "${out}/cluster_lifecycle.log" 2>&1 || true
  for node in "${release_root}"/chainmaker-v2.4.0_alpha-wx-org*.chainmaker.org; do
    : > "${node}/bin/panic.log"
  done

  perl -pi -e "s/contract_method: \".*\"/contract_method: \"${method}\"/; s/contract_name: \".*\"/contract_name: \"${contract}\"/; s/file_name: \".*\"/file_name: \"${file_name}\"/" "${harness}/config/const_config.yml"
  CM_WASMER_FORCE_NO_REUSE=${force_no_reuse} "${chainmaker_root}/scripts/cluster_quick_start.sh" normal >> "${out}/cluster_lifecycle.log" 2>&1

  ready=0
  for _ in $(seq 1 60); do
    if test "$(isolated_pids | wc -l)" -eq 4 && all_nodes_started; then
      ready=1
      break
    fi
    sleep 1
  done
  if test "${ready}" -ne 1 || ! archive_pre_run_environment "${out}" "${force_no_reuse}"; then
    echo 'START_OR_ENV_VERIFICATION_FAILED' | tee -a "${out}/runner_status.log"
    continue
  fi
  sleep 2

  monitor_resources "${out}" "${run_id}" "${mode}" "${contract}.${method}" &
  monitor_pid=$!
  BASELINE_ARCHIVE_SCRIPT="${harness}/archive_node_run.sh" \
  BASELINE_NODE_RUN_ID="${run_id}" \
  BASELINE_NODE_MODE="${mode}" \
  BASELINE_NODE_METHOD="${contract}.${method}" \
  CM_WASMER_FORCE_NO_REUSE=${force_no_reuse} \
  timeout --signal=TERM --kill-after=30s 600s "${tps_binary}" -pool-drain-timeout-sec 180 \
    > >(tee "${out}/toolkit_stdout.log") 2>&1
  status=$?
  kill "${monitor_pid}" 2>/dev/null || true
  wait "${monitor_pid}" 2>/dev/null || true
  printf 'EXIT_STATUS=%s\n' "${status}" | tee -a "${out}/runner_status.log"
  vm_line_count=0
  for vm_log in "${out}"/wx-org*/vm_factory_lines.log; do
    test -f "${vm_log}" || continue
    count=$(grep -cF "contractName:${contract}, contractMethod:${method}" "${vm_log}" || true)
    vm_line_count=$((vm_line_count + count))
  done
  printf 'TARGET_VM_LINE_COUNT=%s\n' "${vm_line_count}" | tee -a "${out}/runner_status.log"
  if test "${status}" -ne 0 || test "${vm_line_count}" -eq 0; then
    echo 'RUN_INVALID_OR_FAILED' | tee -a "${out}/runner_status.log"
  else
    echo 'RUN_VALID' | tee -a "${out}/runner_status.log"
  fi
done
