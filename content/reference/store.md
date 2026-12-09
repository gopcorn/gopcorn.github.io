---
title: "3. Keep data in the store"
weight: 3
type: docs
---

In this chapter, the catalog keeps its products in the store of the kernel. Staff add products with a new operation, `add`. Only an operator can call it.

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

## Step 1: Change the catalog

Replace the contents of `features/catalog/catalog.go` with this code:

```go
// Package catalog shows the products of the shop. Staff add the products.
package catalog

import (
	"context"
	"errors"

	"github.com/gopcorn/kernel/sdk"
)

// Feature is what the kernel loads.
type Feature struct{}

func (Feature) Name() string    { return "catalog" }
func (Feature) Version() string { return "0.2.0" }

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

type listResp struct {
	Products []Product `json:"products"`
}

type getReq struct {
	ID string `json:"id"`
}

func (r *getReq) Validate() error {
	if r.ID == "" {
		return errors.New("id is required")
	}
	return nil
}

// The store keeps keys and values. These are the keys of this feature:
//
//	product:<id>  one Product
//	index         the IDs of all products, in the order they were added
const indexKey = "index"

func productKey(id string) string { return "product:" + id }

func (Feature) Init(h sdk.Host) error {
	h.Handle(sdk.Op{
		Name:     "add",
		Access:   sdk.Admin, // only an operator can add products
		Request:  Product{},
		Response: Product{},
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in Product) (Product, error) {
			// InTx writes all changes or no changes.
			err := h.Store().InTx(ctx, func(tx sdk.Tx) error {
				ids, err := sdk.GetJSON[[]string](ctx, tx, indexKey)
				if err != nil && !errors.Is(err, sdk.ErrNotFound) {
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
	})
	h.Handle(sdk.Op{
		Name:     "list",
		Access:   sdk.Public,
		Response: listResp{},
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, _ struct{}) (listResp, error) {
			out := listResp{Products: []Product{}}
			ids, err := sdk.GetJSON[[]string](ctx, h.Store(), indexKey)
			if errors.Is(err, sdk.ErrNotFound) {
				return out, nil // no products yet
			}
			if err != nil {
				return out, err
			}
			for _, id := range ids {
				p, err := sdk.GetJSON[Product](ctx, h.Store(), productKey(id))
				if err != nil {
					return out, err
				}
				out.Products = append(out.Products, p)
			}
			return out, nil
		}),
	})
	h.Handle(sdk.Op{
		Name:     "get",
		Access:   sdk.Public,
		Request:  getReq{},
		Response: Product{},
		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in getReq) (Product, error) {
			p, err := sdk.GetJSON[Product](ctx, h.Store(), productKey(in.ID))
			if errors.Is(err, sdk.ErrNotFound) {
				return Product{}, sdk.Err(404, "not_found", "no product with this id")
			}
			return p, err
		}),
	})
	return nil
}
```

Important points in this code:

- The store has no "list all keys" function. Thus the feature keeps its own list of IDs in the key `index`.
- `add` reads the index, writes the product and writes the index in one transaction. If one step fails, no step stays.
- `Access: sdk.Admin` lets only operators call `add`. An anonymous caller gets 401. A signed-in user who is not an operator gets 403.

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
