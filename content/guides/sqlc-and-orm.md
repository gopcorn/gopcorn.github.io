---
title: "Guide 4: sqlc and an ORM"
weight: 4
type: docs
---

You can write SQL by hand with `sdk.InSQL`. You can also add sqlc and an ORM. The three work together in one transaction, and the kernel does not change. Your present queries stay as they are.

| Tool | Use it for |
| --- | --- |
| SQL by hand | A short query, or a query that uses a special function of the database |
| sqlc | A fixed query. sqlc reads the SQL and writes typed Go code |
| Bun (an ORM) | A query that changes with the request, for example a list with many filters |

The code is in the [shop example](https://github.com/gopcorn/examples/tree/main/shop). See `internal/kdb`, `sqlc.yaml` and `features/reviews/summary.go`. The tests used sqlc v1.31, pgx v5.14, Bun v1.3 and Postgres 17.

## Read this first: `uuid` and `jsonb`

> **WARNING:** In a features process, do not read a `uuid` or `jsonb` column without a cast. Your code gets wrong data, and there is no error. Cast the column to text in the query: `id::text`, `meta::text`.

This is true for SQL by hand, for sqlc and for an ORM. The kernel sends each value through the socket, and the socket does not know these two types.

| Column | You read it into | Without a cast | With a cast |
| --- | --- | --- | --- |
| `uuid` | `string` | `[0 17 34 ...]`, no error | The correct text |
| `jsonb` | `[]byte` or `string` | `map[a:1]`, no error. This is not JSON | The correct JSON |
| An array, for example `text[]` | Any type | An error | Use `to_jsonb(tags)::text`, or `unnest` for one row for each item |

```sql
-- Wrong in a features process
SELECT id, meta FROM documents;

-- Correct
SELECT id::text AS id, meta::text AS meta FROM documents;
```

A `SELECT *` has the same problem. If a table has a `uuid` or `jsonb` column, write the names of the columns.

A Go slice is not a permitted argument. Send the list as JSON text:

```sql
WHERE author IN (SELECT jsonb_array_elements_text($1::text::jsonb))
```

## Step 1: Copy the adapters

Copy the folder `internal/kdb` from the shop example into your project. It has two small files:

- `kdb.PGX{DB: db}` gives the transaction to the code that sqlc writes.
- `kdb.Bun(db)` gives the transaction to Bun.

The two adapters send each statement through `sdk.SQL`. So the statement runs as the database role of the feature, in the schema of the feature.

## Step 2: Add sqlc

1. Install sqlc v1.31 or later.
2. Write `sqlc.yaml`. Point `schema` at the migrations that the feature has:

   ```yaml
   version: "2"
   sql:
     - engine: postgresql
       schema: features/reviews/migrations
       queries: features/reviews/queries.sql
       gen:
         go:
           package: reviewsdb
           out: features/reviews/reviewsdb
           sql_package: pgx/v5
           emit_json_tags: true
           emit_empty_slices: true
   ```

3. Write the queries in `features/reviews/queries.sql`:

   ```sql
   -- name: ReviewStats :one
   SELECT count(*) AS total, coalesce(avg(stars), 0)::float8 AS average
   FROM reviews WHERE product_id = $1;
   ```

4. Run `sqlc generate`. Add the new Go files to git.

Do steps 3 and 4 again after each new migration.

## Step 3: Use the three together

```go
err := sdk.InSQL(ctx, h.Store(), func(db sdk.SQL) error {
	// sqlc
	stats, err := reviewsdb.New(kdb.PGX{DB: db}).ReviewStats(ctx, in.Product)
	if err != nil {
		return err
	}

	// Bun
	var rows []reviewRow
	q := kdb.Bun(db).NewSelect().Model(&rows).Where("product_id = ?", in.Product)
	if in.MinStars > 0 {
		q = q.Where("stars >= ?", in.MinStars)
	}
	if err := q.Scan(ctx); err != nil {
		return err
	}

	// SQL by hand
	return db.QueryRow(ctx, `SELECT count(*) FROM reviews WHERE product_id = $1`, in.Product).Scan(&n)
})
```

If the function returns an error, the kernel rolls back all the changes, from all three tools.

## Rules

- Use the adapters only in the function that `sdk.InSQL` calls. The transaction ends when the function returns.
- Do not open a transaction in the ORM. `sdk.InSQL` holds the transaction, and `Begin` gives an error.
- Do not let the ORM make or change tables. Use the migration files of `h.Schema`.
- One query returns 10,000 rows or fewer. Use `LIMIT`.
- A query of sqlc that finds no row gives an error. `errors.Is(err, sdk.ErrNotFound)` is true for it.
- The kernel has no `COPY` and no batch. Do not use `:copyfrom` or the `:batch` commands of sqlc.
- These adapters are for Postgres. For MariaDB or SQLite, use the `database/sql` mode of sqlc and the dialect of Bun for that database. We did not test these.
