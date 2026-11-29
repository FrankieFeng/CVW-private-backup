package wasmer

import (
	"bufio"
	"bytes"
	"fmt"
	"os"
	"strconv"
	"strings"
	"sync"
	"testing"
	"unsafe"

	pb "chainmaker.org/chainmaker/pb-go/v2/common"
	wasm "chainmaker.org/chainmaker/vm-wasmer/v2/wasmer-go"
)

func TestPrivateMemoryImage(t *testing.T) {
	if !wasm.PrivateMemoryImageSupported() {
		t.Skip("requires the experimental Native library")
	}
	page := os.Getpagesize()
	contract := &pb.Contract{Name: "cow-synthetic", Version: "1"}
	for _, bad := range []string{
		`(module (memory (export "memory") 2) (data "passive"))`,
		`(module (memory (export "memory") 2) (func $start) (start $start))`,
		`(module (import "env" "memory" (memory 2)) (export "memory" (memory 0)))`,
	} {
		code, err := wasm.Wat2Wasm(bad)
		if err != nil {
			t.Fatal(err)
		}
		if _, err := prepareStaticMemory(code, contract, "cow"); err == nil {
			t.Fatalf("accepted unsupported initialization: %s", bad)
		}
	}

	code, err := wasm.Wat2Wasm(fmt.Sprintf(`(module
		(memory (export "memory") 2 4)
		(data (i32.const 1) "image")
		(data (i32.const %d) "ABCD")
		(func (export "_start")
			i32.const 16 i32.const 16 i32.load i32.const 1 i32.add i32.store)
		(func (export "write") (param i32 i32)
			local.get 0 local.get 1 i32.store)
		(func (export "read") (param i32) (result i32)
			local.get 0 i32.load)
		(func (export "grow") (param i32) (result i32)
			local.get 0 memory.grow))`, page-2))
	if err != nil {
		t.Fatal(err)
	}
	plan, err := prepareStaticMemory(code, contract, "cow")
	if err != nil {
		t.Fatal(err)
	}
	expected := append([]byte(nil), plan.Image...)
	if err := plan.enableCOW(); err != nil {
		t.Fatal(err)
	}
	defer plan.closeCOW()
	engine := wasm.NewEngine()
	defer engine.Close()
	compileStore := wasm.NewStore(engine)
	defer compileStore.Close()
	module, err := wasm.NewModule(compileStore, plan.NoData, nil)
	if err != nil {
		t.Fatal(err)
	}
	defer module.Close()
	plan.Module = module

	type instance struct {
		store *wasm.Store
		inst  *wasm.Instance
		mem   *wasm.Memory
		base  uintptr
	}
	instances := make([]instance, 3)
	for i := range instances {
		store := wasm.NewStore(engine)
		defer store.Close()
		inst, err := wasm.NewInstanceByStore(module, wasm.NewImportObject(), store)
		if err != nil {
			t.Fatal(err)
		}
		defer inst.Close()
		if err := plan.restore(module, inst, code, contract, "cow"); err != nil {
			t.Fatal(err)
		}
		mem, err := inst.Exports.GetMemory("memory")
		if err != nil || !bytes.Equal(mem.Data(), expected) {
			t.Fatalf("initial image %d differs: %v", i, err)
		}
		instances[i] = instance{store, inst, mem, uintptr(unsafe.Pointer(&mem.Data()[0]))}
	}
	var inode string
	for i, target := range instances {
		fields, stats := cowVMA(t, target.base)
		if len(fields) < 6 || fields[1] != "rw-p" || fields[2] != "00000000" ||
			!strings.Contains(fields[5], "memfd:cvw-static-image") || fields[4] == "0" {
			t.Fatalf("instance %d unexpected map: %v", i, fields)
		}
		if i > 0 && (fields[4] != inode || target.base == instances[0].base) {
			t.Fatal("expected distinct virtual addresses with the same backing inode")
		}
		inode = fields[4]
		t.Logf("instance %d before writes: %v %v", i, fields, stats)
		if stats["Shared_Clean"]+stats["Shared_Dirty"] == 0 {
			t.Fatal("smaps shows no shared resident pages")
		}
	}
	call := func(target instance, name string, args ...interface{}) (interface{}, error) {
		fn, err := target.inst.Exports.GetFunction(name)
		if err != nil {
			return nil, err
		}
		return fn(args...)
	}
	if _, err := call(instances[0], "_start"); err != nil {
		t.Fatal(err)
	}
	if instances[0].mem.Data()[16] != 1 || instances[1].mem.Data()[16] != 0 {
		t.Fatal("_start state escaped its instance")
	}
	for _, target := range instances[1:] {
		if _, err := call(target, "_start"); err != nil || target.mem.Data()[16] != 1 {
			t.Fatalf("independent _start: %v", err)
		}
	}
	var wg sync.WaitGroup
	errs := make(chan error, len(instances))
	for i, target := range instances {
		wg.Add(1)
		go func(i int, target instance) {
			defer wg.Done()
			_, err := call(target, "write", int32(page-2), int32(i+1))
			errs <- err
		}(i, target)
	}
	wg.Wait()
	close(errs)
	for err := range errs {
		if err != nil {
			t.Fatal(err)
		}
	}
	for i, target := range instances {
		value, err := call(target, "read", int32(page-2))
		if err != nil || value != int32(i+1) {
			t.Fatalf("instance %d crossed-page read: value=%v error=%v", i, value, err)
		}
		_, stats := cowVMA(t, target.base)
		t.Logf("instance %d after writes: %v", i, stats)
		if stats["Private_Dirty"] < 2*page/1024 {
			t.Fatal("cross-page write did not privatize both pages")
		}
	}
	fromFile := make([]byte, len(expected))
	if _, err := plan.cowBacking.ReadAt(fromFile, 0); err != nil || !bytes.Equal(fromFile, expected) {
		t.Fatalf("backing mutated: %v", err)
	}
	if _, err := plan.cowBacking.WriteAt([]byte{1}, 0); err == nil {
		t.Fatal("sealed image accepted a write")
	}
	for i, delta := range []int32{0, 1, 1, 1} {
		target := instances[0]
		value, err := call(target, "grow", delta)
		if want := []int32{2, 2, 3, -1}[i]; err != nil || value != want {
			t.Fatalf("grow %d: got %v, want %d, error=%v", i, value, want, err)
		}
	}
	if len(instances[0].mem.Data()) != 4*65536 || len(instances[1].mem.Data()) != 2*65536 ||
		instances[0].mem.Data()[page-2] != 1 || instances[0].mem.Data()[3*65536] != 0 {
		t.Fatal("growth changed prior data, fresh zero pages, or another instance")
	}
	if _, err := call(instances[0], "write", int32(4*65536-4), int32(7)); err != nil {
		t.Fatal(err)
	}
	if _, err := call(instances[0], "read", int32(4*65536)); err == nil {
		t.Fatal("out-of-bounds read did not trap")
	}
	for _, target := range instances {
		target.inst.Close()
		target.store.Close()
	}
	plan.closeCOW()
	maps, err := os.ReadFile("/proc/self/maps")
	if err != nil {
		t.Fatal(err)
	}
	if strings.Contains(string(maps), "memfd:cvw-static-image") {
		t.Fatal("private image still mapped after every instance and store closed")
	}
}

func cowVMA(t *testing.T, address uintptr) ([]string, map[string]int) {
	t.Helper()
	file, err := os.Open("/proc/self/smaps")
	if err != nil {
		t.Fatal(err)
	}
	defer file.Close()
	var header []string
	stats := make(map[string]int)
	scanner := bufio.NewScanner(file)
	for scanner.Scan() {
		fields := strings.Fields(scanner.Text())
		if len(fields) < 2 {
			continue
		}
		if low, high, ok := strings.Cut(fields[0], "-"); ok {
			start, e1 := strconv.ParseUint(low, 16, 64)
			end, e2 := strconv.ParseUint(high, 16, 64)
			if e1 == nil && e2 == nil {
				if header != nil {
					break
				}
				if uint64(address) >= start && uint64(address) < end {
					header = fields
				}
			}
		} else if header != nil {
			stats[strings.TrimSuffix(fields[0], ":")], _ = strconv.Atoi(fields[1])
		}
	}
	if err := scanner.Err(); err != nil {
		t.Fatal(err)
	}
	return header, stats
}
