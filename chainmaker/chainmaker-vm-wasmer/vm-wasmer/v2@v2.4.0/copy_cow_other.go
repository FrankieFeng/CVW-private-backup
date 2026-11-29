//go:build !linux

package wasmer

import (
	"errors"

	wasm "chainmaker.org/chainmaker/vm-wasmer/v2/wasmer-go"
)

var errCOWUnsupported = errors.New("private memory images require Linux")

func (p *staticMemoryPlan) enableCOW() error { return errCOWUnsupported }

func (p *staticMemoryPlan) mapCOW(*wasm.Memory) error { return errCOWUnsupported }
