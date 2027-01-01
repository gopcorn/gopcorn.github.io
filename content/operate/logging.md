---
title: "Logs"
weight: 2
type: docs
---

By default the kernel writes JSON lines to stderr at level info, as it always
has. The `log:` section of the config file, or `KERNEL_LOG_*` variables, change
where lines go, how they look, and how log files are rotated.

```yaml
log:
  level: info              # debug | info | warn | error
  format: json             # json | text
  output: both             # stderr (default) | stdout | file | both (stdout and file)
  add_source: false        # file and line of each call
  time_format: ""          # a Go layout, or unix, or unix_ms
  keys: { level: severity, msg: message }    # rename built-in keys (time, level, msg, source)
  redact: [msisdn]         # more attribute names to mask
  file:
    path: /var/log/kernel/kernel.log
    mode: "0640"
    max_size_mb: 100       # rotate before a line would pass this size; 0 = never
    max_age_days: 14       # delete rotated files older than this; 0 = keep
    max_backups: 10        # keep this many rotated files; 0 = keep all
    compress: true         # gzip rotated files
  audit_file: /var/log/kernel/audit.log     # the admin audit log, rotated with the same settings
```

| Variable | Setting |
| --- | --- |
| `KERNEL_LOG_LEVEL`, `KERNEL_LOG_FORMAT`, `KERNEL_LOG_OUTPUT` | level, format, output |
| `KERNEL_LOG_FILE` | `file.path` (and output `file` when none is set) |
| `KERNEL_LOG_FILE_MODE`, `KERNEL_LOG_MAX_SIZE_MB`, `KERNEL_LOG_MAX_AGE_DAYS`, `KERNEL_LOG_MAX_BACKUPS`, `KERNEL_LOG_COMPRESS` | `file.*` |
| `KERNEL_LOG_ADD_SOURCE`, `KERNEL_LOG_REDACT` | `add_source`, `redact` (comma separated) |
| `KERNEL_LOG_BUFFER` | The size of the log buffer in development (default 2000, `0` = off). Production ignores it. See [Read the log with the admin API](#read-the-log-with-the-admin-api) |
| `KERNEL_AUDIT_LOG` | `audit_file` (mode 0600 unless `file.mode` is set) |

Environment variables win over the file.

## Rotation

The kernel names a rotated file like `kernel-20260102T150405.000.log` (with `.gz` when
compressed) in the same directory. A line is never split across files.
Rotation is by size, not by clock. For daily files, use `logrotate` and let the
kernel reopen the file. **SIGHUP reopens the log and audit files**.

## Level while running

```sh
curl -XPUT -H "Authorization: Bearer $TOKEN" $ADMIN/admin/log-level -d '{"level":"debug"}'
```

Needs the scope `log:write`. The kernel audits the change. `GET` shows the level.

## Read the log with the admin API

The route `GET /admin/logs` shows the newest log lines (kernel 1.8.0 and
later). The token needs the scope `log:read`. The setting `KERNEL_ENV` selects
where the lines come from:

| `KERNEL_ENV` | Source of the lines | `source` in the answer |
| --- | --- | --- |
| Empty or `development` | A buffer in the memory of the kernel | `buffer` |
| `production` | The end of the current log file | `file` |

`kernelctl dev` sets `KERNEL_ENV=development` when it is not set. A value in
the environment or in `kernel.env` wins.

```sh
curl -H "Authorization: Bearer $TOKEN" "$ADMIN/admin/logs?level=warn&q=timeout&limit=50"
```

| Query | Meaning |
| --- | --- |
| `level` | `debug`, `info`, `warn` or `error`. The route returns lines at this level or higher |
| `q` | Text to find in the message or in an attribute value. Case does not matter |
| `limit` | The maximum number of lines. The default is 200. The maximum is 500 |
| `after` | The `cursor` of an earlier answer. The route returns only lines that are newer |

The answer has these fields:

- `source`: `buffer` or `file`.
- `lines`: the lines, newest first. Each line has `seq`, `time`, `level`, `msg` and `attrs`. It has `request_id` and `trace_id` when they exist.
- `cursor`: the position of the newest line. Send it as `after` in the next request to get only new lines.
- `size`: in development, the capacity of the buffer. In production, the number of bytes that the kernel read.
- `dropped`: in development, the number of lines that the kernel overwrote since start. In production, it is always 0.
- `file_id`: in production only. The device and the inode of the log file, as `<device>:<inode>`. A new value tells you that the file rotated.

### In development: the log buffer

In development, the kernel keeps its newest log lines in memory.
`KERNEL_LOG_BUFFER` sets the number of lines. The default is 2000. The value `0`
turns the buffer off. Then the route answers 404. A negative number or a word
stops the kernel at start.

The buffer keeps only the lines that the log level lets through. The kernel
masks the values before it stores them. A masked value shows as `***`.
When the buffer is full, the kernel overwrites the oldest line.

`seq` is a sequence number. `cursor` is the highest `seq`. It is 0 when the buffer is empty.

### In production: the log file

In production, the kernel keeps no buffer. `KERNEL_LOG_BUFFER` has no effect.
The route reads the end of the current log file. The kernel writes a log file
only when `output` is `file` or `both`. Use `both` to keep the lines on stdout
for your platform:

```sh
KERNEL_ENV=production
KERNEL_LOG_OUTPUT=both
KERNEL_LOG_FILE=/var/log/kernel/kernel.log
```

These rules apply:

- The path comes from the config only. A request cannot select a file.
- The kernel opens the file read-only. It reads at most the last 1 MiB.
- The kernel does not read rotated or compressed files.
- The kernel keeps the result for 2 seconds. Requests in this time get the same lines.
- The logger masked the values when it wrote the file. The kernel adds no masking.
- `seq` is the byte offset where the line starts. `cursor` is the file size at the time of the read.
- If the file is smaller than `after`, the file rotated. The route then returns the newest lines of the new file.

With `format: json`, the kernel reads the names from `keys` and the time from
`time_format`. Other fields go into `attrs`. A field in a group gets a dotted
name, for example `http.status`. The kernel skips a line that is not complete
and a line that is not JSON.

With `format: text`, each line is the `msg` of one
result, and `level` is empty. When you set `level` in the query, the route
skips these lines. `q` finds text in them.

The route answers 404 in these cases:

| Case | Error |
| --- | --- |
| Production, output `stderr` or `stdout` | `the kernel writes no log file: set KERNEL_LOG_OUTPUT=both and KERNEL_LOG_FILE to read logs here` |
| Production, the kernel cannot open or read the file | `the log file cannot be read` |
| Development, `KERNEL_LOG_BUFFER=0` | `the log buffer is off (it runs only when KERNEL_ENV is empty or development)` |

## What is on each line

Lines written for a request carry `request_id`, and `trace_id` when tracing is
on. In the kernel process, the logger of a feature
(`h.Log()`) adds `feature`. In a features process it does not: write
`h.Log().With("feature", "orders")`. Attribute names such as
`authorization`, `cookie`, `password`, `token`, `api_key` and anything ending in
`_token`, `_secret`, `_password` or `_key` are masked as `***`. That is a safety
net, not a reason to log secrets.

## In your own program

`adapters/logging.New(cfg, os.Stdout, os.Stderr)` returns a logger with the
same behaviour, a `Level` you can change, `Reopen` and `Close`. Pass its logger
to `client.Config.Log` for a features process.

### A features process

`client.Config.Log` takes the logger. Read the same `KERNEL_LOG_*` variables
(or your own prefix) and reopen the file on `SIGHUP`:

```go
var lc logging.Config
if err := lc.ApplyEnv(os.Getenv); err != nil {
	log.Fatal(err)
}
lg, err := logging.New(lc, os.Stdout, os.Stderr)
if err != nil {
	log.Fatal(err)
}
defer lg.Close()
hup := make(chan os.Signal, 1)
signal.Notify(hup, syscall.SIGHUP)
go func() {
	for range hup {
		lg.Reopen()
	}
}()
cfg := client.Config{Log: lg.Logger /* , ... */}
```

The features process then logs to its own rotated file. Give it a different
`KERNEL_LOG_FILE` from the kernel's, or the two processes write to one file.

#### Show these lines on the dashboard

The lines of a features process do not go to the kernel. So `GET /admin/logs` of
the kernel does not have them. To see them on the [Logs page](/dashboard/logs/),
serve them from the features process:

1. Copy `internal/featurelog` from the [shop example](https://github.com/gopcorn/examples/tree/main/shop) into your project.
   It keeps the newest 2,000 lines in memory and serves them on `GET /admin/logs`.
   It masks the same attribute names as the kernel.
2. Use its logger in `client.Config`:

   ```go
   logger, err := featurelog.Start(os.Getenv)
   if err != nil {
   	log.Fatal(err)
   }
   cfg := client.Config{Log: logger /* , ... */}
   ```

3. Set the variables of the features process:

   | Variable | Meaning |
   | --- | --- |
   | `FEATURES_LOG_ADDR` | The address to listen on, for example `10.0.1.11:9191`. If it is empty, the process does not serve the lines |
   | `FEATURES_LOG_TOKEN` | The token that the dashboard sends. Use 16 characters or more |
   | `FEATURES_LOG_TLS_CERT`, `FEATURES_LOG_TLS_KEY` | The certificate and its key, for HTTPS |
   | `FEATURES_LOG_FILE` | A log file for this process. Do not use the file of the kernel |

4. Add `feature_logs` to the kernel in the [kernels file](/dashboard/kernels/#log-lines-of-a-features-process) of the dashboard.

> **CAUTION:** Log lines hold request details. In production, use HTTPS and a private network for this address.
