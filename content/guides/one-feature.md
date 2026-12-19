---
title: "Guide 1: one feature"
weight: 1
type: docs
---


In this guide, you make one feature, `counter`. It counts hits for each name. It uses the store of the kernel, so the same code works on memory, SQLite, Postgres or MongoDB.

**Before you start:** make a project. See the [Quick start](/getting-started/).

## Step 1: Write the feature

1. Make the feature and add it to `cmd/features/main.go`:

   ```sh
   kernelctl new feature counter
   ```

2. Make the feature in three files. A feature that has one operation is small, but a feature grows. If you start with one file for the feature, one for the code that its operations share and one for each operation, a new operation is a new file, and no file gets long. All the files are in the package `counter`, so each file sees the names in the others.

   | File | What it holds |
   | --- | --- |
   | `counter.go` | The feature: its name and `Init`. `Init` only lists the operations. |
   | `model.go` | The types, and the keys of the store. |
   | `hit.go` | One operation: its request type and a function that returns the `sdk.Op`. |

   Replace the contents of `features/counter/counter.go`:

   ```go
   package counter

   import "github.com/gopcorn/kernel/sdk"

   type Feature struct{}

   func (Feature) Name() string { return "counter" }

   // Init only lists the operations. Each one is in its own file.
   func (Feature) Init(h sdk.Host) error {
   	h.Handle(hitOp(h))
   	return nil
   }
   ```

   Make `features/counter/model.go`:

   ```go
   package counter

   type Count struct {
   	N int `json:"n"`
   }

   func countKey(name string) string { return "count:" + name }
   ```

   Make `features/counter/hit.go`:

   ```go
   package counter

   import (
   	"context"
   	"errors"

   	"github.com/gopcorn/kernel/sdk"
   )

   type hitReq struct {
   	Name string `json:"name"`
   }

   func hitOp(h sdk.Host) sdk.Op {
   	return sdk.Op{
   		Name:     "hit",
   		Access:   sdk.Public,
   		Request:  hitReq{},
   		Response: Count{},
   		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in hitReq) (Count, error) {
   			if in.Name == "" {
   				return Count{}, sdk.Err(400, "bad_request", "name is required")
   			}
   			var out Count
   			err := h.Store().InTx(ctx, func(tx sdk.Tx) error {
   				cur, err := sdk.GetJSON[Count](ctx, tx, countKey(in.Name))
   				if err != nil && !errors.Is(err, sdk.ErrNotFound) {
   					return err
   				}
   				cur.N++
   				out = cur
   				return sdk.PutJSON(ctx, tx, countKey(in.Name), cur)
   			})
   			return out, err
   		}),
   	}
   }
   ```

Important points in this code:

- `hitOp` is a function that takes the host and returns an `sdk.Op`. `Init` passes it to `h.Handle`. `countKey` is in `model.go`, because the operation uses it two times.
- `Access: sdk.Public` lets all callers use the operation. `sdk.User` needs a signed-in user. `sdk.Admin` needs an operator. If you do not set `Access`, all callers get 403.
- For a finer rule, add `Requires: []string{"counter:reset"}`. Then the caller must also hold that scope. A caller without it gets 403 `missing_scope`. See [Scopes](/reference/sign-in/).
- `sdk.JSON` decodes the body, calls your function and encodes the answer. `sdk.Err(400, ...)` becomes an error response with that status. To let the kernel set the `code` for you, use `sdk.StatusError(http.StatusBadRequest, "name is required")`. The response has the code `bad_request`.
- `InTx` writes all changes or no changes. A missing key returns `sdk.ErrNotFound`.
- The handler gets a context. The kernel cancels the context when the timeout ends. Give the context to all calls that can wait.

## Step 2: Run it

1. Start the kernel and the features process:

   ```sh
   kernelctl dev
   ```

2. In a second terminal, call the operation two times:

   ```sh
   curl -XPOST localhost:8080/v1/counter/hit -d '{"name":"home"}'
   curl -XPOST localhost:8080/v1/counter/hit -d '{"name":"home"}'
   ```

   Result: the first call returns `{"n":1}`. The second call returns `{"n":2}`.

3. Switch the feature off:

   ```sh
   KERNEL_ADMIN_TOKEN=change-me-please-0123 kernelctl features off counter
   ```

   Result: the next call returns 503 `feature_disabled`.

This kernel has no sign-in config, so all callers are anonymous. That is correct for a `Public` operation. Guide 2 adds sign-in.

## Step 3: Test it

You can test the feature without a database. The test uses a kernel in memory.

1. Replace the contents of `features/counter/counter_test.go` with this code:

   ```go
   package counter

   import (
   	"context"
   	"strings"
   	"testing"
   	"time"

   	"github.com/gopcorn/kernel/kernel"
   	"github.com/gopcorn/kernel/sdk"
   )

   func TestHitCounts(t *testing.T) {
   	k := kernel.New(kernel.WithTimeout(time.Second))
   	if err := k.Use(Feature{}); err != nil {
   		t.Fatal(err)
   	}
   	if err := k.Start(); err != nil {
   		t.Fatal(err)
   	}
   	hit := func() sdk.Response {
   		return k.Dispatch(context.Background(), sdk.Request{Feature: "counter", Op: "hit", Body: []byte(`{"name":"home"}`)})
   	}
   	hit()
   	if r := hit(); r.Status != 200 || !strings.Contains(string(r.Body), `"n":2`) {
   		t.Fatalf("got %d %s", r.Status, r.Body)
   	}
   }
   ```

2. The test makes a real kernel, so the project needs the `kernel` module. Get it, then run the tests:

   ```sh
   go get github.com/gopcorn/kernel/kernel@latest
   go test -race ./...
   ```

   Only the test imports the `kernel` module. The features process does not.

The data stays in memory until you give the kernel a storage. Guide 3 shows how.
