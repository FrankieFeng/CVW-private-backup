package wasmer

import (
    "context"
    "errors"
    "testing"
)

func TestRootRequestBudget(t *testing.T) {
    for _, limit := range []int{32, 0, 10000} {
        owner, err := NewSafeFreshOwner(limit, nil)
        if err != nil { t.Fatal(err) }
        completed := 0
        for i := 0; i < 64; i++ {
            err = owner.Do(context.Background(), func() error { completed++; return nil })
            if limit == 32 && i >= 32 {
                if !errors.Is(err, ErrOwnerClosed) { t.Fatalf("limit32 call%d: %v", i, err) }
            } else if err != nil { t.Fatal(err) }
        }
        expected := 64
        if limit == 32 { expected = 32 }
        if completed != expected { t.Fatalf("limit%d completed%d", limit, completed) }
        if err = owner.Stop(context.Background()); err != nil { t.Fatal(err) }
        if err = owner.Do(context.Background(), func() error { return nil }); !errors.Is(err, ErrOwnerClosed) {
            t.Fatalf("stopped unlimited Owner accepted request: %v", err)
        }
    }
    if _, err := NewSafeFreshOwner(-1, nil); err == nil { t.Fatal("negative budget accepted") }
}
