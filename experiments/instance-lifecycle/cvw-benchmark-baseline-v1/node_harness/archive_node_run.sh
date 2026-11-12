#!/usr/bin/env bash
set -euo pipefail

run_id=${BASELINE_NODE_RUN_ID:?BASELINE_NODE_RUN_ID is required}
mode=${BASELINE_NODE_MODE:?BASELINE_NODE_MODE is required}
method=${BASELINE_NODE_METHOD:?BASELINE_NODE_METHOD is required}
experiment_root=/home/frankie/mygitprojects/.worktrees/cvw-original-pool-reuse-12methods/experiments/instance-lifecycle/cvw-benchmark-baseline-v1
harness_root=${experiment_root}/node_harness
release_root=/home/frankie/mygitprojects/.worktrees/chainmaker-baseline-v1/build/release
out=${experiment_root}/NODE_RAW_LOGS/${run_id}

mkdir -p "${out}"
{
  echo "run_id=${run_id}"
  echo "mode=${mode}"
  echo "method=${method}"
  date --iso-8601=seconds
} > "${out}/archive_context.txt"

cp -p "${harness_root}/config/const_config.yml" "${out}/const_config.yml"
cp -p "${harness_root}/config/clients.yml" "${out}/clients.yml"

: > "${out}/processes.tsv"
for pid in $(pgrep -x chainmaker || true); do
  exe=$(readlink -f "/proc/${pid}/exe" 2>/dev/null || true)
  case "${exe}" in
    "${release_root}"/*/bin/chainmaker)
      printf '%s\t%s\n' "${pid}" "${exe}" >> "${out}/processes.tsv"
      tr '\0' '\n' < "/proc/${pid}/environ" > "${out}/pid-${pid}.environ"
      ;;
  esac
done

for node_dir in "${release_root}"/chainmaker-v2.4.0_alpha-wx-org*.chainmaker.org; do
  node=$(basename "${node_dir}" | sed -E 's/.*-(wx-org[0-9]+)\.chainmaker\.org/\1/')
  node_out=${out}/${node}
  mkdir -p "${node_out}/logs" "${node_out}/config"
  cp -a "${node_dir}/log/." "${node_out}/logs/"
  find "${node_dir}/config" -type f \( -name 'chainmaker.yml' -o -name 'bc1.yml' -o -name 'log.yml' \) -exec cp -p {} "${node_out}/config/" \;
  sha256sum "${node_dir}/bin/chainmaker" "${node_dir}/bin/chainmaker.pre-baseline-v1" "${node_dir}/lib/libwasmer.so" > "${node_out}/binary_sha256.txt"
  # Read only rotated hourly files. system.log points at the same content and
  # including both would duplicate every VM/Gas evidence line.
  grep -h 'vm_factory.go:' "${node_dir}"/log/system.log.[0-9]* > "${node_out}/vm_factory_lines.log" || true
  grep -hiE 'gas.?used|GasUsed' "${node_dir}"/log/system.log.[0-9]* > "${node_out}/gas_lines.log" || true
done

sha256sum "${harness_root}/contract/claim_demo/"*-go.wasm > "${out}/toolkit_guest_sha256.txt"
