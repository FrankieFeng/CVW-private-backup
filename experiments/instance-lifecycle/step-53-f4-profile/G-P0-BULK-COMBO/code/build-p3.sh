#!/usr/bin/env bash
set -euxo pipefail
g=$(cd "$(dirname "$0")/.." && pwd)
old="$g/../B-F4-SINGLE-USE-INVENTORY/fix-01/build"
cache="$HOME/cvw-f4-cow-37-e3e56dc4"
pack="$HOME/cvw-step51-revalidation-01/unified/payload-arena"
src="$g/build/source"
test ! -e "$src"
mkdir -p "$g/build" "$g/raw/build"
cp -a --reflink=auto "$old/source" "$src"
cp -a "$old/tests" "$g/build/tests"
cp "$g/../B-F4-SINGLE-USE-INVENTORY/fix-01/extra_test.go" "$g/build/tests/step53_g_extra_test.go"
vm="$src/chainmaker/chainmaker-vm-wasmer/vm-wasmer/v2@v2.4.0"
sha256sum "$pack/native/libwasmer.so" "$pack/guest/"{erc721,bigInput}.wasm "$vm/"{vm_pool,runtime,sim_context,step53_inventory}.go > "$g/raw/build/INPUT_SHA256SUMS"
"$cache/toolchain/go1.25.0/bin/gofmt" -w "$g/code/"*.go
python3 "$g/code/prepare.py" "$g" "$vm" "$g/build/tests"
python3 - "$g/build" "$vm" <<'PY'
from pathlib import Path
import json,sys
b,v=map(Path,sys.argv[1:])
(b/'overlay.json').write_text(json.dumps({'Replace':{str(v/p.name):str(p) for p in (b/'tests').glob('*_test.go')}}))
PY
export GOROOT="$cache/toolchain/go1.25.0" GOTOOLCHAIN=local CGO_ENABLED=1 GOPROXY=off GOFLAGS=-buildvcs=false GOMAXPROCS=2
export GOWORK="$src/go.work" LD_LIBRARY_PATH="$pack/native" GOMODCACHE="$cache/gomod" GOCACHE="$cache/gobuildcache"
cd "$vm"
for group in G0 G1 G2 G3; do
  elf="$g/build/$group.test"
  "$GOROOT/bin/go" test -p=2 -ldflags="-checklinkname=0 -X chainmaker.org/chainmaker/vm-wasmer/v2.step53GGroup=$group" -overlay="$g/build/overlay.json" -c -o "$elf" .
  sha256sum "$elf" >> "$g/raw/build/ELF_SHA256SUMS"
  "$GOROOT/bin/go" version -m "$elf" > "$g/raw/build/$group.buildinfo"
done
systemd-run --user --quiet --wait --pipe --collect -p MemoryMax=3G -p MemorySwapMax=0 -p TasksMax=600 -p CPUAffinity=0-15 -p RuntimeMaxSec=140 --setenv=LD_LIBRARY_PATH="$LD_LIBRARY_PATH" --setenv=GOMAXPROCS=2 "$g/build/G3.test" -test.run='^TestStep53(StartBoundary|InputCopyBytes)$' -test.v > "$g/raw/build/UNIT.log" 2>&1
