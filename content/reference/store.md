---
title: "3. Keep data in the store"
weight: 3
type: docs
---

In this chapter, the catalog keeps its products in the store of the kernel. Staff add products with a new operation, `add`. Only an operator can call it. The catalog also grows, so you split it into files.

## The store

Each feature has its own store. It is a key-value store:

| Method | What it does |
| --- | --- |
| `Get(ctx, key)` | Returns the value. A missing key returns `sdk.ErrNotFound`. |
| `Put(ctx, key, value)` | Writes the value. |
| `Delete(ctx, key)` | Removes the key. |
| `InTx(ctx, func(tx sdk.Tx) error)` | Runs the function in a transaction. If the function returns an error, no change stays. |

`sdk.GetJSON[T]` and `sdk.PutJSON` read and write JSON values. They work on the store and on a transaction.

A feature cannot read the store of another feature. The kernel gives each feature its own place: its own schema in Postgres, its own database in MariaDB, or its own file in SQLite. In this chapter, the store is in memory, in the kernel. Chapter 5 moves it to Postgres. The feature code does not change.

## Step 1: Split the catalog into files

The catalog now has three operations and logic that more than one operation uses. One file would grow long, and a change to one operation would sit among the others. Thus split the feature. All the files are in the package `catalog`, so each file sees the names in the other files.

| File | What it holds |
| --- | --- |
| `catalog.go` | The feature: its name, its version and `Init`. `Init` only lists the operations. |
| `model.go` | The types, the keys of the store and the functions that more than one operation uses. |
| `add.go`, `list.go`, `get.go` | One operation in each file: its request and response types, its `Validate` method and one function that returns the `sdk.Op`. |

Use this layout for each feature that has more than one operation:

- Write each operation as a function that takes the host and returns an `sdk.Op`, for example `func addOp(h sdk.Host) sdk.Op`. `Init` calls `h.Handle(addOp(h))`.
- Write code that two operations use one time, in `model.go`. In the catalog, `add` and `list` both read the list of IDs, and `list` and `get` both read a product. Thus `model.go` has `loadIndex` and `loadProduct`. When the code changes, you change it in one place.
- A function in `model.go` takes an `sdk.Tx`. The store and a transaction are both an `sdk.Tx`, so the same function works inside and outside `InTx`.
- Keep the tests in one file, `catalog_test.go`. A test calls the feature through `Dispatch`, so it does not change when you move code between files.

Make the files. First, replace the contents of `features/catalog/catalog.go`:

```go
// Package catalog shows the products of the shop. Staff add the products.
package catalog

import "github.com/gopcorn/kernel/sdk"

// Feature is what the kernel loads.
type Feature struct{}

func (Feature) Name() string    { return "catalog" }
func (Feature) Version() string { return "0.2.0" }

// Init only lists the operations. Each operation is in its own file.
func (Feature) Init(h sdk.Host) error {
	h.Handle(addOp(h))
	h.Handle(listOp(h))
	h.Handle(getOp(h))
	return nil
}
```

Make `features/catalog/model.go`:

```go
package catalog

import (
	"context"
	"errors"

	"github.com/gopcorn/kernel/sdk"
)

// Product is one thing that the shop sells. Price is in cents.
type Product struct {
	ID    string `json:"id"`
	Name  string `json:"name"`
	Price int64  `json:"price"`
}

// Validate runs before the handler of "add". An error becomes the answer.
func (p *Product) Validate() error {
	if p.ID == "" || p.Name == "" || p.Price <= 0 {
		return errors.New("id, name and a positive price are required")
	}
	return nil
}

// The store keeps keys and values. These are the keys of this feature:
//
//	product:<id>  one Product
//	index         the IDs of all products, in the order they were added
const indexKey = "index"

func productKey(id string) string { return "product:" + id }

// loadIndex returns the IDs of all products. No products yet is not an error.
// "add" and "list" both need it. tx can be the store or a transaction.
func loadIndex(ctx context.Context, tx sdk.Tx) ([]string, error) {
	ids, err := sdk.GetJSON[[]string](ctx, tx, indexKey)
	if errors.Is(err, sdk.ErrNotFound) {
		return nil, nil
	}
	return ids, err
}

// loadProduct returns one product. A missing product gives sdk.ErrNotFound.
func loadProduct(ctx context.Context, tx sdk.Tx, id string) (Product, error) {
	return sdk.GetJSON[Product](ctx, tx, productKey(id))
}
```

Make `features/catalog/add.go`:

```go
package catalog

import (
	"context"

	"github.com/gopcorn/kernel/sdk"
)

func addOp(h sdk.Host) sdk.Op {
	return sdk.Op{
		Name:     "add",
		Access:   sdk.Admin, // only an operator can add products
		Request:  Product{},
		Response: Product{},
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in Product) (Product, error) {
			// InTx writes all changes or no changes.
			err := h.Store().InTx(ctx, func(tx sdk.Tx) error {
				ids, err := loadIndex(ctx, tx)
				if err != nil {
					return err
				}
				if _, err := tx.Get(ctx, productKey(in.ID)); err == nil {
					return sdk.Err(409, "exists", "a product with this id exists")
				}
				if err := sdk.PutJSON(ctx, tx, productKey(in.ID), in); err != nil {
					return err
				}
				return sdk.PutJSON(ctx, tx, indexKey, append(ids, in.ID))
			})
			return in, err
		}),
	}
}
```

Make `features/catalog/list.go`:

```go
package catalog

import (
	"context"

	"github.com/gopcorn/kernel/sdk"
)

type listResp struct {
	Products []Product `json:"products"`
}

func listOp(h sdk.Host) sdk.Op {
	return sdk.Op{
		Name:     "list",
		Access:   sdk.Public,
		Response: listResp{},
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, _ struct{}) (listResp, error) {
			out := listResp{Products: []Product{}}
			ids, err := loadIndex(ctx, h.Store())
			if err != nil {
				return out, err
			}
			for _, id := range ids {
				p, err := loadProduct(ctx, h.Store(), id)
				if err != nil {
					return out, err
				}
				out.Products = append(out.Products, p)
			}
			return out, nil
		}),
	}
}
```

Make `features/catalog/get.go`:

```go
package catalog

import (
	"context"
	"errors"

	"github.com/gopcorn/kernel/sdk"
)

type getReq struct {
	ID string `json:"id"`
}

func (r *getReq) Validate() error {
	if r.ID == "" {
		return errors.New("id is required")
	}
	return nil
}

func getOp(h sdk.Host) sdk.Op {
	return sdk.Op{
		Name:     "get",
		Access:   sdk.Public,
		Request:  getReq{},
		Response: Product{},
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in getReq) (Product, error) {
			p, err := loadProduct(ctx, h.Store(), in.ID)
			if errors.Is(err, sdk.ErrNotFound) {
				return Product{}, sdk.Err(404, "not_found", "no product with this id")
			}
			return p, err
		}),
	}
}
```

Important points in this code:

- The store has no "list all keys" function. Thus the feature keeps its own list of IDs in the key `index`. `loadIndex` reads it. A missing index is not an error: it means that there are no products yet.
- `add` reads the index, writes the product and writes the index in one transaction. If one step fails, no step stays.
- `Access: sdk.Admin` lets only operators call `add`. An anonymous caller gets 401. A signed-in user who is not an operator gets 403.
- `get` turns `sdk.ErrNotFound` into a 404 with a clear message. `list` does not, because a product that is in the index but not in the store is a fault in the data, not a missing product. The caller gets 500 and the kernel logs the error.

## Step 2: Test it through the kernel

A test with `sdktest` skips the checks of the kernel. To test the access levels, make a real kernel in the test and call `Dispatch`. `Dispatch` does all the checks of an HTTP call.

Replace the contents of `features/catalog/catalog_test.go` with this code:

```go
package catalog

import (
	"context"
	"strings"
	"testing"
	"time"

	"github.com/gopcorn/kernel/kernel"
	"github.com/gopcorn/kernel/sdk"
)

// start makes a kernel in memory with the catalog. It does the same checks
// as the real server: access levels, flags and timeouts.
func start(t *testing.T) *kernel.Kernel {
	t.Helper()
	k := kernel.New(kernel.WithTimeout(time.Second))
	if err := k.Use(Feature{}); err != nil {
		t.Fatal(err)
	}
	if err := k.Start(); err != nil {
		t.Fatal(err)
	}
	return k
}

func call(k *kernel.Kernel, op, body string, c sdk.Caller) sdk.Response {
	return k.Dispatch(context.Background(), sdk.Request{Feature: "catalog", Op: op, Body: []byte(body), Caller: c})
}

func TestAddThenGet(t *testing.T) {
	k := start(t)
	staff := sdk.Caller{Kind: sdk.Operator, Subject: "staff-1"}
	anyone := sdk.Caller{}

	if r := call(k, "add", `{"id":"book","name":"A book","price":1200}`, staff); r.Status != 200 {
		t.Fatalf("add: %d %s", r.Status, r.Body)
	}
	if r := call(k, "add", `{"id":"book","name":"A book","price":1200}`, staff); r.Status != 409 {
		t.Fatalf("add twice: %d, want 409", r.Status)
	}
	if r := call(k, "get", `{"id":"book"}`, anyone); r.Status != 200 || !strings.Contains(string(r.Body), `"price":1200`) {
		t.Fatalf("get: %d %s", r.Status, r.Body)
	}
	if r := call(k, "add", `{"id":"pen","name":"A pen","price":150}`, anyone); r.Status != 401 {
		t.Fatalf("anonymous add: %d, want 401", r.Status)
	}
}
```

This test makes a real kernel, so the project needs the `kernel` module. Get it, then run the tests:

```sh
go get github.com/gopcorn/kernel/kernel@latest
go test -race ./...
```

Only the test imports the `kernel` module. The features process does not.

## Step 3: Run it

1. Start the kernel and the features process:

   ```sh
   kernelctl dev
   ```

2. Call the operations:

   ```sh
   curl -XPOST localhost:8080/v1/catalog/list
   # 200 {"products":[]}

   curl -XPOST localhost:8080/v1/catalog/add -d '{"id":"book","name":"A book","price":1200}'
   # 401 {"error":{"code":"unauthorized","message":"sign in first"}}
   ```

   The catalog is empty, and nobody can add products. The kernel does not know who calls, so all callers are anonymous. Chapter 4 adds sign-in.

> **NOTE:** The data is in memory, in the kernel. It goes away when the kernel stops. Chapter 5 keeps it in Postgres.

## All options

**SQL tables.** The key-value store works on all storage. On Postgres, MariaDB and SQLite, a feature can also have its own SQL tables. Chapter 5 shows how.

**Keys for each tenant.** If your callers belong to customer organisations (tenants), put the tenant at the start of each key, for example `r.Caller.Tenant + ":product:" + id`. Then the data of each tenant stays apart. Chapter 10 tells about tenants.

**Transactions on Postgres.** On Postgres, the kernel opens one transaction for each request, before the handler, when the feature runs in the kernel process. It commits the transaction when the handler succeeds. For a feature in a features process, `InTx` is one transaction on the kernel for the time of the call, and each `Get`, `Put` or `Delete` outside `InTx` is a separate transaction.
