---
title: "5. Keep data in Postgres"
weight: 5
type: docs
---

In this chapter, the kernel keeps the data in Postgres. Then the products and the on/off switches stay after a restart. You change only the settings of the kernel. The features do not change.

## Step 1: Start the services

This chapter and the next ones use Postgres, Redis and Kafka. Docker Compose starts all three on your computer.

1. Make the file `compose.yaml` in the project directory:

   ```yaml
   # Services for the shop on your computer: Postgres, Redis and Kafka.
   # Start them with "docker compose up -d --wait". Stop them with "docker compose down".
   services:
     postgres:
       image: postgres:17
       environment:
         POSTGRES_USER: shop
         POSTGRES_PASSWORD: shop
         POSTGRES_DB: shop
       ports: ["5432:5432"]
       healthcheck:
         test: ["CMD", "pg_isready", "-U", "shop"]
         interval: 2s
         retries: 30
     redis:
       image: redis:7
       ports: ["6379:6379"]
       healthcheck:
         test: ["CMD", "redis-cli", "ping"]
         interval: 2s
         retries: 30
     kafka:
       image: apache/kafka:4.1.0
       ports: ["9092:9092"]
       healthcheck:
         test: ["CMD-SHELL", "/opt/kafka/bin/kafka-broker-api-versions.sh --bootstrap-server localhost:9092 > /dev/null"]
         interval: 5s
         retries: 30
   ```

2. Start the services:

   ```sh
   docker compose up -d --wait
   ```

   Result: the three containers are `Healthy`.

## Step 2: Tell the kernel to use Postgres

The kernel connects to Postgres. Your features process does not. It has no database password.

Add the address of the database to `kernel.env` in the project directory:

```sh
KERNEL_AUTH_CONFIG=auth.yaml
DATABASE_URL=postgres://shop:shop@localhost:5432/shop?sslmode=disable
```

With `DATABASE_URL`, the kernel does these things:

- It gives the store of each feature to Postgres: one schema and one database role for each feature.
- It keeps the on/off switches in Postgres, in the table `kernel.flags`. Then all kernels that use the database share them.
- It makes `GET /readyz` answer 503 when Postgres does not answer.
- It makes an outbox table for events. Chapter 8 uses it.

## Step 3: Run it

1. Start the kernel and the features process. `kernelctl dev` reads `kernel.env`:

   ```sh
   kernelctl dev
   ```

2. Add a product and switch `hello` off:

   ```sh
   curl -XPOST localhost:8080/v1/catalog/add -H "X-Api-Key: $STAFF_KEY" -d '{"id":"book","name":"A book","price":1200}'
   kernelctl features off hello
   ```

3. Stop `kernelctl dev` with Ctrl+C, then start it again.

4. Look at the data:

   ```sh
   curl -XPOST localhost:8080/v1/catalog/list
   # 200 {"products":[{"id":"book","name":"A book","price":1200}]}
   kernelctl features
   ```

   ```text
   FEATURE  VERSION  STATE  OPS  TENANTS
   catalog  0.2.0    on     3    -
   hello    0.1.0    off    1    -
   ```

   Result: the product and the switch stayed after the restart.

5. Look at the database. Each feature has its own schema:

   ```sh
   docker compose exec postgres psql -U shop -c '\dn'
   docker compose exec postgres psql -U shop -c "select key, convert_from(value, 'UTF8') from catalog.kv"
   ```

   ```text
        key      |                convert_from
   --------------+--------------------------------------------
    product:book | {"id":"book","name":"A book","price":1200}
    index        | ["book"]
   ```

> **NOTE:** The products from chapter 4 were in memory, so they are not in Postgres. Add the pen again if you want it.

## All options

### Your own SQL tables and migrations

The key-value store is enough for the shop. When a feature needs queries, for example "all reviews of a product", it can have its own SQL tables. It gives its SQL migrations to the kernel in `Init`. The features process sends them to the kernel, and the kernel applies them at startup, before it accepts requests. The SQL statements of the feature run on the kernel. The features process has no database connection.

This example is a `reviews` feature. It has two migrations: the first makes the table, and a later one adds a column.

1. Make the feature:

   ```sh
   kernelctl new feature reviews
   rm features/reviews/reviews_test.go
   mkdir features/reviews/migrations
   ```

2. Make the first migration, `features/reviews/migrations/0001_create_reviews.sql`:

   ```sql
   -- One review for each product and author.
   CREATE TABLE reviews (
   	product_id text NOT NULL,
   	author     text NOT NULL,
   	stars      int  NOT NULL CHECK (stars BETWEEN 1 AND 5),
   	PRIMARY KEY (product_id, author)
   );
   ```

3. Make the second migration, `features/reviews/migrations/0002_add_comment.sql`. In a real project, you add a file like this one later, when the table must change:

   ```sql
   -- A later change: reviews can have a comment.
   ALTER TABLE reviews ADD COLUMN comment text NOT NULL DEFAULT '';
   ```

4. Make the feature in files, as in chapter 3. Use `reviews.go` for the feature, `model.go` for shared types, and one file for each operation. Replace the contents of `features/reviews/reviews.go` with this code:

   ```go
   // Package reviews keeps reviews in its own SQL table.
   package reviews

   import (
   	"embed"
   	"io/fs"

   	"github.com/gopcorn/kernel/sdk"
   )

   // The migrations are in the binary. The kernel applies them at startup.
   //
   //go:embed migrations/*.sql
   var migrations embed.FS

   type Feature struct{}

   func (Feature) Name() string { return "reviews" }

   func (Feature) Init(h sdk.Host) error {
   	sub, err := fs.Sub(migrations, "migrations")
   	if err != nil {
   		return err
   	}
   	h.Schema(sdk.Schema{Migrations: sub})

   	h.Handle(addOp(h))
   	h.Handle(listOp(h))
   	return nil
   }
   ```

5. Make `features/reviews/model.go`. It holds the types that more than one operation uses:

   ```go
   package reviews

   type productReq struct {
   	Product string `json:"product"`
   }

   type review struct {
   	Author  string `json:"author"`
   	Stars   int    `json:"stars"`
   	Comment string `json:"comment"`
   }
   ```

6. Make `features/reviews/add.go`:

   ```go
   package reviews

   import (
   	"context"
   	"errors"

   	"github.com/gopcorn/kernel/sdk"
   )

   type addReq struct {
   	Product string `json:"product"`
   	Stars   int    `json:"stars"`
   	Comment string `json:"comment"`
   }

   // Validate runs before the handler. The table also refuses bad stars,
   // but then the caller gets 500 in place of a clear answer.
   func (r *addReq) Validate() error {
   	if r.Product == "" || r.Stars < 1 || r.Stars > 5 {
   		return errors.New("product and stars from 1 to 5 are required")
   	}
   	return nil
   }

   // addOp: a signed-in user writes or changes their review of a product.
   func addOp(h sdk.Host) sdk.Op {
   	return sdk.Op{
   		Name:    "add",
   		Access:  sdk.User,
   		Request: addReq{},
   		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in addReq) (struct{}, error) {
   			return struct{}{}, sdk.InSQL(ctx, h.Store(), func(db sdk.SQL) error {
   				_, err := db.Exec(ctx, `INSERT INTO reviews (product_id, author, stars, comment) VALUES ($1, $2, $3, $4)
   					 ON CONFLICT (product_id, author) DO UPDATE SET stars = EXCLUDED.stars, comment = EXCLUDED.comment`,
   					in.Product, r.Caller.Subject, in.Stars, in.Comment)
   				return err
   			})
   		}),
   	}
   }
   ```

7. Make `features/reviews/list.go`:

   ```go
   package reviews

   import (
   	"context"

   	"github.com/gopcorn/kernel/sdk"
   )

   type listResp struct {
   	Count   int      `json:"count"`
   	Average float64  `json:"average"`
   	Reviews []review `json:"reviews"`
   }

   // listOp: anyone reads the reviews of a product, with the average.
   func listOp(h sdk.Host) sdk.Op {
   	return sdk.Op{
   		Name:     "list",
   		Access:   sdk.Public,
   		Request:  productReq{},
   		Response: listResp{},
   		Handle: sdk.JSON(func(ctx context.Context, r sdk.Request, in productReq) (listResp, error) {
   			out := listResp{Reviews: []review{}}
   			err := sdk.InSQL(ctx, h.Store(), func(db sdk.SQL) error {
   				err := db.QueryRow(ctx,
   					`SELECT count(*), coalesce(avg(stars), 0)::float8 FROM reviews WHERE product_id = $1`,
   					in.Product).Scan(&out.Count, &out.Average)
   				if err != nil {
   					return err
   				}
   				rows, err := db.Query(ctx,
   					`SELECT author, stars, comment FROM reviews WHERE product_id = $1 ORDER BY author`,
   					in.Product)
   				if err != nil {
   					return err
   				}
   				defer rows.Close()
   				for rows.Next() {
   					var rv review
   					if err := rows.Scan(&rv.Author, &rv.Stars, &rv.Comment); err != nil {
   						return err
   					}
   					out.Reviews = append(out.Reviews, rv)
   				}
   				return rows.Err()
   			})
   			return out, err
   		}),
   	}
   }
   ```

8. Restart `kernelctl dev`, then call the operations:

   ```sh
   curl -XPOST localhost:8080/v1/reviews/add -H "X-Api-Key: $ALICE_KEY" -d '{"product":"book","stars":4}'
   # 200 {}
   curl -XPOST localhost:8080/v1/reviews/add -H "X-Api-Key: $STAFF_KEY" -d '{"product":"book","stars":5,"comment":"Very good"}'
   # 200 {}
   curl -XPOST localhost:8080/v1/reviews/add -H "X-Api-Key: $ALICE_KEY" -d '{"product":"book","stars":9}'
   # 422 {"error":{"code":"invalid_request","message":"product and stars from 1 to 5 are required"}}
   curl -XPOST localhost:8080/v1/reviews/list -d '{"product":"book"}'
   # 200 {"count":2,"average":4.5,"reviews":[{"author":"alice","stars":4,"comment":""},{"author":"staff-1","stars":5,"comment":"Very good"}]}
   ```

9. Look at the table:

   ```sh
   docker compose exec postgres psql -U shop -c '\d reviews.reviews'
   ```

   ```text
                   Table "reviews.reviews"
      Column   |  Type   | Collation | Nullable | Default
   ------------+---------+-----------+----------+----------
    product_id | text    |           | not null |
    author     | text    |           | not null |
    stars      | integer |           | not null |
    comment    | text    |           | not null | ''::text
   ```

Rules for migrations:

- Name the files `NNNN_name.sql`, for example `0001_create_reviews.sql`. The kernel applies each file one time, in name order, and only forward. There are no "down" migrations.
- The kernel records each file that it applied, with a checksum. On Postgres, the record is in the table `kernel.migrations`. On MariaDB, it is in `kernel_migrations` in the database of the feature. **Never change a file after the kernel applied it.** If you change it, the kernel does not start:

  ```text
  feature reviews: prepare storage: migration reviews/0001_create_reviews.sql was changed after it was applied; add a new file instead
  ```

  To change a table, add a new file, as `0002_add_comment.sql` does.
- On Postgres, only one kernel applies the migrations at a time (it uses an advisory lock). The others wait.
- The tables are in the schema of the feature. On Postgres, the kernel makes a database role for each feature, and that role owns the tables.

> **WARNING:** In a features process, do not read a `uuid` or `jsonb` column without a cast. Your code gets wrong data, and there is no error. Cast the column to text in the query: `id::text`, `meta::text`. See [sqlc and an ORM](/guides/sqlc-and-orm/#read-this-first-uuid-and-jsonb).

Rules for SQL in a handler:

- Run SQL with `sdk.InSQL(ctx, h.Store(), func(db sdk.SQL) error {...})`. It opens a transaction and gives `fn` an `sdk.SQL` with `Exec`, `Query` and `QueryRow`. Always `Close` the rows of a `Query`. Before sdk v1.4.0 you wrote this helper yourself: `tx.(sdk.SQL)` inside `h.Store().InTx`, with 501 `no_sql` when the assertion fails.
- Validate the input before you write it. A constraint of the table also refuses bad values, but the caller then gets 500 `internal`.
- A storage without SQL does not give `sdk.SQL`: `sdk.InSQL` answers 501 `no_sql`. If the storage is MongoDB or in memory, a feature with migrations stops the kernel at startup. The message names the feature. This is true for kernel v1.4.0 and later. Before v1.4.0, the in-memory storage accepted migrations.
- The statements run on the kernel, on the connection of the transaction. If `InTx` returns an error, the kernel rolls back the SQL together with the key-value changes.
- A `Query` sends all rows to the features process in one message. It sends 10,000 rows or fewer. Use `LIMIT` and read a larger result in pages.
- A query that finds no row with `QueryRow(...).Scan` gives an error for which `errors.Is(err, sdk.ErrNotFound)` is true. This is also true for the original error of the database (`pgx.ErrNoRows` or `sql.ErrNoRows`), in the kernel process and in a features process.
- A column of a type that the socket does not know, for example a Postgres `numeric`, comes back as text. Cast it in the query, for example `avg(stars)::float8`. Times come back in UTC. A `uuid` or `jsonb` column does not come back as correct text: see the warning above.
- You can also use sqlc or an ORM in the same transaction. See [sqlc and an ORM](/guides/sqlc-and-orm/).

**The same feature on MariaDB and SQLite.** Each database has its own SQL. The migrations and the queries change. The rest of the Go code stays the same. The kernel applies the files of the storage that it uses. Keep the files for one database in the feature.

To use another database, change the settings of the kernel. Set `MARIADB_DSN` or `SQLITE_DIR` in place of `DATABASE_URL`. You do not change the features process.

{{< tabs >}}
{{< tab name="Postgres" >}}
`0001_create_reviews.sql`:

```sql
-- One review for each product and author.
CREATE TABLE reviews (
	product_id text NOT NULL,
	author     text NOT NULL,
	stars      int  NOT NULL CHECK (stars BETWEEN 1 AND 5),
	PRIMARY KEY (product_id, author)
);
```

`0002_add_comment.sql`:

```sql
-- A later change: reviews can have a comment.
ALTER TABLE reviews ADD COLUMN comment text NOT NULL DEFAULT '';
```

The queries use `$1`, `$2` for values, and `ON CONFLICT` to change a review that exists:

```sql
INSERT INTO reviews (product_id, author, stars, comment) VALUES ($1, $2, $3, $4)
  ON CONFLICT (product_id, author) DO UPDATE SET stars = EXCLUDED.stars, comment = EXCLUDED.comment;

SELECT count(*), coalesce(avg(stars), 0)::float8 FROM reviews WHERE product_id = $1;

SELECT author, stars, comment FROM reviews WHERE product_id = $1 ORDER BY author;
```
{{< /tab >}}
{{< tab name="MariaDB" >}}
`0001_create_reviews.sql`. A key column needs a length, so the columns are `VARCHAR`:

```sql
-- One review for each product and author.
CREATE TABLE reviews (
	product_id VARCHAR(64)  NOT NULL,
	author     VARCHAR(128) NOT NULL,
	stars      INT          NOT NULL CHECK (stars BETWEEN 1 AND 5),
	PRIMARY KEY (product_id, author)
);
```

`0002_add_comment.sql`:

```sql
-- A later change: reviews can have a comment.
ALTER TABLE reviews ADD COLUMN comment TEXT NOT NULL DEFAULT '';
```

The queries use `?` for values, and `ON DUPLICATE KEY UPDATE` to change a review that exists:

```sql
INSERT INTO reviews (product_id, author, stars, comment) VALUES (?, ?, ?, ?)
  ON DUPLICATE KEY UPDATE stars = VALUES(stars), comment = VALUES(comment);

SELECT count(*), CAST(coalesce(avg(stars), 0) AS DOUBLE) FROM reviews WHERE product_id = ?;

SELECT author, stars, comment FROM reviews WHERE product_id = ? ORDER BY author;
```

> **NOTE:** MariaDB cannot roll back `CREATE` and `ALTER`. If a migration fails halfway, repair the database by hand before the next start.
{{< /tab >}}
{{< tab name="SQLite" >}}
`0001_create_reviews.sql`:

```sql
-- One review for each product and author.
CREATE TABLE reviews (
	product_id TEXT    NOT NULL,
	author     TEXT    NOT NULL,
	stars      INTEGER NOT NULL CHECK (stars BETWEEN 1 AND 5),
	PRIMARY KEY (product_id, author)
);
```

`0002_add_comment.sql`:

```sql
-- A later change: reviews can have a comment.
ALTER TABLE reviews ADD COLUMN comment TEXT NOT NULL DEFAULT '';
```

The queries use `?` for values, and `ON CONFLICT` to change a review that exists:

```sql
INSERT INTO reviews (product_id, author, stars, comment) VALUES (?, ?, ?, ?)
  ON CONFLICT (product_id, author) DO UPDATE SET stars = excluded.stars, comment = excluded.comment;

SELECT count(*), coalesce(avg(stars), 0.0) FROM reviews WHERE product_id = ?;

SELECT author, stars, comment FROM reviews WHERE product_id = ? ORDER BY author;
```
{{< /tab >}}
{{< /tabs >}}

### Other storage

All storage adapters pass the same contract tests. So a feature works the same on each of them. Set one of these variables on the kernel. Set only one. The kernel refuses to start with two.

| Storage | Setting of the kernel | Notes |
| --- | --- | --- |
| Postgres | `DATABASE_URL=postgres://user:pass@host:5432/db` | A schema and a role for each feature. A transaction for each request (for features in the kernel process). A durable outbox for events (chapter 8). The default for production. |
| MariaDB or MySQL | `MARIADB_DSN=user:pass@tcp(host:3306)/` | A database for each feature. No role for each feature. DDL is not transactional. No outbox. |
| SQLite | `SQLITE_DIR=./data` | One file for each feature in the directory. Pure Go, no cgo. Only one process can use the files. Good for tests, laptops and small edge installations. No outbox. |
| MongoDB | `MONGODB_URI=mongodb://host:27017/?replicaSet=rs0` | Key-value only: no SQL and no migrations. `InTx` needs a replica set. No outbox. |
| Memory | Nothing (the default) | The data goes away when the kernel stops. |

The kernel keeps its switches in the same storage. In an [embedded kernel](/reference/embedded/) you choose the storage in Go code with the `adapters` module.

### Other places for the switches

| Flag store | Use |
| --- | --- |
| `kernel.NewMemoryFlags()` | The default. Switches go away at a restart. |
| `kernel.NewFileFlags(path)` | A JSON file. For one kernel process only. The ready-made kernel uses it when you set `KERNEL_FLAGS_FILE`. |
| `postgres.NewFlags`, `mariadb.NewFlags` | A table that all kernels share. |
| Your own | In an embedded kernel, implement `kernel.FlagStore` (`Load`, `Save`). For tenant switches and rollouts, also implement `kernel.SettingStore`. Without it, those two features answer 501. |
