---
title: "6. Cache data in Redis"
weight: 6
type: docs
---

In this chapter, the catalog keeps each product in a cache for 5 minutes. Then `get` reads Postgres less often. The kernel keeps the cache in Redis.

## Cache key spaces

A feature declares each cache key space that it uses, with a time to live (TTL). Then it gets a handle for the space:

```go
h.Keys(sdk.KeySpace{Name: "product", TTL: 5 * time.Minute})
cache := h.Key("product")
```

The handle has `Get(ctx, key)`, `Set(ctx, key, value)` and `Delete(ctx, key)`. `Get` returns the value, and `ok` is false when the key is not there.

The kernel puts the name of the feature at the start of each key. Thus two features cannot see or change the cache keys of each other.

## Step 1: Use the cache in the catalog

Replace the contents of `features/catalog/catalog.go` with this code:

```go
// Package catalog shows the products of the shop. Staff add the products.
package catalog

import (
	"context"
	"encoding/json"
	"errors"
	"time"

	"github.com/gopcorn/kernel/sdk"
)

// Feature is what the kernel loads.
type Feature struct{}

func (Feature) Name() string    { return "catalog" }
func (Feature) Version() string { return "0.3.0" }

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
	// A cache key space. Each product stays in the cache for 5 minutes.
	h.Keys(sdk.KeySpace{Name: "product", TTL: 5 * time.Minute})
	cache := h.Key("product")

	h.Handle(sdk.Op{
		Name:     "add",
		Access:   sdk.Admin,                 // only an operator...
		Requires: []string{"catalog:write"}, // ...that holds this scope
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
			// 1. Look in the cache first.
			if b, ok, err := cache.Get(ctx, in.ID); err == nil && ok {
				var p Product
				if json.Unmarshal(b, &p) == nil {
					return p, nil
				}
			}
			// 2. If it is not there, read the store.
			p, err := sdk.GetJSON[Product](ctx, h.Store(), productKey(in.ID))
			if errors.Is(err, sdk.ErrNotFound) {
				return Product{}, sdk.Err(404, "not_found", "no product with this id")
			}
			if err != nil {
				return Product{}, err
			}
			// 3. Put it in the cache for the next call. A cache error is not
			// a reason to fail the request.
			if b, err := json.Marshal(p); err == nil {
				_ = cache.Set(ctx, in.ID, b)
			}
			return p, nil
		}),
	})
	return nil
}
```

Important points in this code:

- The cache is only a copy. The store is the real data. If the cache fails, `get` reads the store.
- A product never changes after `add`. Thus the cache can never show an old product. If your data changes, delete the cache key when you change the data.

Run the tests. They use a cache in memory:

```sh
go test -race ./...
```

## Step 2: Use Redis in the server

1. In `cmd/server/main.go`, add the import:

   ```go
   "github.com/gopcorn/kernel/adapters/redis"
   ```

2. Add this code immediately before the line `k := kernel.New(opts...)`:

   ```go
   // Redis keeps the cache. Without it, the cache is in memory.
   if url := os.Getenv("REDIS_URL"); url != "" {
   	rdb, err := redis.Open(url)
   	must(err)
   	defer rdb.Close()
   	opts = append(opts,
   		kernel.WithCache(redis.New(rdb)),
   		kernel.WithReadinessCheck("redis", func(ctx context.Context) error { return rdb.Ping(ctx).Err() }),
   	)
   }
   ```

3. Update the module file:

   ```sh
   go mod tidy
   ```

## Step 3: Run it

1. Start the server with `REDIS_URL` too:

   ```sh
   export REDIS_URL=redis://localhost:6379
   go run ./cmd/server
   ```

2. Get a product, then look in Redis:

   ```sh
   curl -XPOST localhost:8080/v1/catalog/get -d '{"id":"book"}'
   # 200 {"id":"book","name":"A book","price":1200}
   docker compose exec redis redis-cli --scan
   # catalog:product:book
   docker compose exec redis redis-cli ttl catalog:product:book
   # 299
   ```

   Result: the key has the name of the feature, the space and the ID. It goes away after 5 minutes.

## All options

**Keys that do not expire.** A space needs a positive `TTL` or `Persistent: true`. It cannot have both, and it cannot have neither:

```go
h.Keys(sdk.KeySpace{Name: "settings", Persistent: true})
```

A mistake in a space, or `h.Key` for a space that is not declared, stops the kernel at startup.

**Valkey.** Valkey uses the same protocol as Redis. `redis.Open` accepts `redis://`, `rediss://` (TLS), `valkey://` and `valkeys://` (TLS) URLs.

**No cache server.** Without `kernel.WithCache`, the cache is in memory, in each kernel process. Each process has its own copy.
