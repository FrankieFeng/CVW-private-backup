package wasmer

/*
#cgo LDFLAGS: -ldl
#include <dlfcn.h>
#include <wasmer.h>

typedef bool (*cvw_private_image_fn)(wasm_memory_t *, int, size_t);

static cvw_private_image_fn cvw_private_image_lookup(void) {
	return (cvw_private_image_fn)dlsym(RTLD_DEFAULT, "cvw_wasm_memory_install_private_image");
}

static bool cvw_private_image_call(cvw_private_image_fn install, wasm_memory_t *memory, int fd, size_t len) {
	return install(memory, fd, len);
}
*/
import "C"

import "runtime"

// PrivateMemoryImageSupported reports whether the current Native library exposes the experiment ABI.
func PrivateMemoryImageSupported() bool {
	return C.cvw_private_image_lookup() != nil
}

// InstallPrivateImage installs an immutable file as the initial memory image.
// The caller must own exclusive access to a new instance of a module with no data or start section.
func (m *Memory) InstallPrivateImage(fd uintptr, length int) error {
	install := C.cvw_private_image_lookup()
	if install == nil {
		return newErrorWith("native Wasmer lacks the private memory image ABI")
	}
	err := maybeNewErrorFromWasmer(func() bool {
		return !bool(C.cvw_private_image_call(install, m.inner(), C.int(fd), C.size_t(length)))
	})
	runtime.KeepAlive(m)
	if err != nil {
		return err
	}
	return nil
}
