package wasmer

import (
	"fmt"
	"os"

	wasm "chainmaker.org/chainmaker/vm-wasmer/v2/wasmer-go"
	"golang.org/x/sys/unix"
)

func (p *staticMemoryPlan) enableCOW() error {
	if !wasm.PrivateMemoryImageSupported() {
		return fmt.Errorf("native Wasmer lacks the private memory image ABI")
	}
	fd, err := unix.MemfdCreate("cvw-static-image", unix.MFD_CLOEXEC|unix.MFD_ALLOW_SEALING)
	if err != nil {
		return err
	}
	file := os.NewFile(uintptr(fd), "cvw-static-image")
	keep := false
	defer func() {
		if !keep {
			_ = file.Close()
		}
	}()
	if err := file.Truncate(int64(len(p.Image))); err != nil {
		return err
	}
	for _, span := range p.Ranges {
		if _, err := file.WriteAt(p.Image[span.Begin:span.End], int64(span.Begin)); err != nil {
			return err
		}
	}
	seals := unix.F_SEAL_WRITE | unix.F_SEAL_SHRINK | unix.F_SEAL_GROW | unix.F_SEAL_SEAL
	if _, err := unix.FcntlInt(file.Fd(), unix.F_ADD_SEALS, seals); err != nil {
		return err
	}
	p.cowBacking = file
	p.cowSize = len(p.Image)
	p.Image = nil
	keep = true
	return nil
}

func (p *staticMemoryPlan) mapCOW(memory *wasm.Memory) error {
	if memory.DataSize() != uint(p.cowSize) {
		return fmt.Errorf("static template memory length mismatch")
	}
	raw, err := p.cowBacking.SyscallConn()
	if err != nil {
		return err
	}
	var mapErr error
	if err := raw.Control(func(fd uintptr) {
		mapErr = memory.InstallPrivateImage(fd, p.cowSize)
	}); err != nil {
		return err
	}
	return mapErr
}
