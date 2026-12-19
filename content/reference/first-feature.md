---
title: "2. Write your first feature"
weight: 2
type: docs
---

In this chapter, you write the `catalog` feature. It shows a fixed list of products. Anyone can call it.

## Step 1: Make the feature

1. Make the feature:

   ```sh
   kernelctl new feature catalog
   ```

   Result: the command makes `features/catalog/` and adds the feature to the list in `cmd/features/main.go`:

   ```go
   catalog.Feature{},
   ```

2. Replace the contents of `features/catalog/catalog.go` with this code:

   ```go
   // Package catalog shows the products of the shop.
   package catalog

   import (
   	"context"
   	"errors"

   	"github.com/gopcorn/kernel/sdk"
   )

   // Feature is what the kernel loads.
   type Feature struct{}

   func (Feature) Name() string    { return "catalog" }
   func (Feature) Version() string { return "0.1.0" }

   // Product is one thing that the shop sells. Price is in cents.
   type Product struct {
   	ID    string `json:"id"`
   	Name  string `json:"name"`
   	Price int64  `json:"price"`
   }

   // products is the fixed list for this chapter. Chapter 3 moves it to the store.
   var products = []Product{
   	{ID: "book", Name: "A book", Price: 1200},
   	{ID: "pen", Name: "A pen", Price: 150},
   }

   type listResp struct {
   	Products []Product `json:"products"`
   }

   type getReq struct {
   	ID string `json:"id"`
   }

   // Validate runs before the handler. An error becomes the answer.
   func (r *getReq) Validate() error {
   	if r.ID == "" {
   		return errors.New("id is required")
   	}
   	return nil
   }

   func (Feature) Init(h sdk.Host) error {
   	h.Handle(sdk.Op{
   		Name:     "list",
   		Access:   sdk.Public,
   		Response: listResp{},
   		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, _ struct{}) (listResp, error) {
   			return listResp{Products: products}, nil
   		}),
   	})
   	h.Handle(sdk.Op{
   		Name:     "get",
   		Access:   sdk.Public,
   		Request:  getReq{},
   		Response: Product{},
   		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in getReq) (Product, error) {
   			for _, p := range products {
   				if p.ID == in.ID {
   					return p, nil
   				}
   			}
   			return Product{}, sdk.Err(404, "not_found", "no product with this id")
   		}),
   	})
   	return nil
   }
   ```

## Step 2: Understand the code

A feature is a Go value with two methods:

- `Name()` gives the name of the feature. The name is the first part of each URL: `/v1/catalog/...`. Each feature must have a different name.
- `Init(h sdk.Host)` declares the operations. The features process calls it one time, when it starts.

`Version()` is optional. `kernelctl features`, the catalog and the dashboard show it.

Each `sdk.Op` is one operation:

| Field | Meaning |
| --- | --- |
| `Name` | The second part of the URL: `/v1/catalog/get`. |
| `Access` | Who can call it. `sdk.Public` lets all callers in, also anonymous callers. Chapter 4 tells about the other levels. **Always set it.** An operation without `Access` refuses all callers. |
| `Request`, `Response` | Examples of the body types. They are only for the catalog of operations (`kernelctl ops` and the dashboard). The kernel does not check bodies. |
| `Handle` | The function that runs. |

`sdk.JSON` changes a typed function into a handler. It does these steps:

1. It decodes the request body into the request type. A body that is not JSON gets 400 `bad_request`. An empty body gives the zero value.
2. If the request type has a `Validate() error` method, it calls it. An error from `Validate` becomes the answer 422 `invalid_request`, with the text of the error as the message. Thus return a plain error, for example `errors.New("id is required")`.
3. It calls your function.
4. It encodes your answer as JSON with status 200. If your function returns an error from `sdk.Err(status, code, message)`, the caller gets that status and the JSON `{"error":{"code":...,"message":...}}`. Another error gives 500 `internal`. The kernel logs the details, but the caller does not see them.

**One file for now.** `catalog` has two operations and little logic, so it stays in one file. This is right for a small feature. When a feature grows, split it into files. Chapter 3 shows how.

## Step 3: Write a test

Replace the contents of `features/catalog/catalog_test.go` with this code:

```go
package catalog

import (
	"context"
	"strings"
	"testing"

	"github.com/gopcorn/kernel/sdk"
	"github.com/gopcorn/kernel/sdk/sdktest"
)

func TestGet(t *testing.T) {
	h := sdktest.New(t, Feature{})
	ctx := context.Background()

	res := h.Do(ctx, "get", sdk.Caller{}, []byte(`{"id":"book"}`))
	if res.Status != 200 || !strings.Contains(string(res.Body), `"price":1200`) {
		t.Fatalf("get book: %d %s", res.Status, res.Body)
	}
	if res := h.Do(ctx, "get", sdk.Caller{}, []byte(`{"id":"car"}`)); res.Status != 404 {
		t.Fatalf("get car: %d, want 404", res.Status)
	}
	if res := h.Do(ctx, "get", sdk.Caller{}, []byte(`{}`)); res.Status != 422 {
		t.Fatalf("get without id: %d, want 422", res.Status)
	}
}
```

`sdktest.New` makes a fake host for one feature. It calls `Init` and fails the test if `Init` fails. `h.Do` calls an operation directly, without the checks of the kernel. Chapter 3 shows a test with all the checks.

Run the tests:

```sh
go test -race ./...
```

## Step 4: Run it

1. Start the kernel and the features process:

   ```sh
   kernelctl dev
   ```

2. In a second terminal, call the operations. Each comment shows the answer:

   ```sh
   curl -XPOST localhost:8080/v1/catalog/list
   # 200 {"products":[{"id":"book","name":"A book","price":1200},{"id":"pen","name":"A pen","price":150}]}

   curl -XPOST localhost:8080/v1/catalog/get -d '{"id":"pen"}'
   # 200 {"id":"pen","name":"A pen","price":150}

   curl -XPOST localhost:8080/v1/catalog/get -d '{"id":"car"}'
   # 404 {"error":{"code":"not_found","message":"no product with this id"}}

   curl -XPOST localhost:8080/v1/catalog/get -d '{}'
   # 422 {"error":{"code":"invalid_request","message":"id is required"}}

   curl -XPOST localhost:8080/v1/catalog/get -d 'not json'
   # 400 {"error":{"code":"bad_request","message":"invalid character 'o' in literal null (expecting 'u')"}}

   curl -XPOST localhost:8080/v1/catalog/nope
   # 404 {"error":{"code":"unknown_op","message":"nope"}}
   ```

3. Switch the feature off, call it, and switch it on again:

   ```sh
   export KERNEL_ADMIN_TOKEN=change-me-please-0123
   kernelctl features off catalog
   curl -XPOST localhost:8080/v1/catalog/list
   # 503 {"error":{"code":"feature_disabled","message":"catalog"}}
   kernelctl features on catalog
   ```

   The switch works while the kernel runs. You do not change code. Chapter 10 tells about switches for one tenant and for a share of users.

4. Look at the operations:

   ```sh
   kernelctl ops catalog
   ```

   ```text
   FEATURE  OPERATION  ACCESS  REQUIRES  GUARDS  POLICY
   catalog  get        public  -         -       -
   catalog  list       public  -         -       -
   ```

## All options

**A handler without sdk.JSON.** For full control of the answer, write a `sdk.Handler` directly. It gets the raw request and returns a `sdk.Response`:

```go
Handle: func(ctx context.Context, r sdk.Request) sdk.Response {
	if len(r.Body) == 0 {
		return sdk.Fail(400, "bad_request", "send a body")
	}
	return sdk.Response{Status: 200, Body: []byte(`{"ok":true}`)}
},
```

If a handler returns status `0`, the kernel sends `200`. `sdk.Fail(status, code, message)` makes an error response with the standard JSON.

**Another success status with sdk.JSON.** If the response type has a method `HTTPStatus() int` (the interface `sdk.Statuser`), `sdk.JSON` uses that status in place of 200. For example, return 201 for a new item.

**What a handler gets.** `sdk.Request` has these fields:

| Field | Meaning |
| --- | --- |
| `Feature`, `Op` | The names of the feature and the operation. |
| `Body` | The raw request body. |
| `Key` | The `Idempotency-Key` header of the request. Chapter 7 uses it. |
| `Caller` | Who calls. Chapter 4 uses it. |
| `Headers` | Only the headers that the operation lists in `Op.Headers`. Chapter 9 uses it. |

**The context.** Each handler gets a `context.Context`. The kernel cancels it when the timeout ends (10 seconds by default; set `KERNEL_TIMEOUT` to change it). Give the context to each call that can wait, for example a database call or an HTTP call. Go cannot stop a function from outside.

**The logger.** `h.Log()` gives a `*slog.Logger` for the feature. Each line has the name of the feature and the request ID. Use the `...Context` methods, for example `h.Log().InfoContext(ctx, "added", "id", id)`.

**Where the features are listed.** `cmd/features/main.go` lists the features in the call to `client.Run`. `kernelctl new feature` adds each new feature to that list. If you write the line yourself, add the import and one line, for example `catalog.Feature{},`. The features process loads the features in the order of the list. In an embedded kernel (chapter 15), you use `k.Use(feature)` in place of the list.
