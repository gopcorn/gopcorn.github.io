---
title: "16. Configure, log and measure"
weight: 16
type: docs
---

In this chapter, you give the shop a config file, put the logs in a rotated file, and read the metrics. You do not change the code of a feature, except to let it read its own settings.

You need the project of the earlier chapters. The examples use the ready-made kernel with a features process (chapter 12).

## Step 1: Let a feature read its own settings

A feature reads its settings from its own part of the config file. The part is `features.<name>`. A feature cannot read the part of another feature.

In `Init`, set the defaults in a struct. Then call `h.Config`:

```go
type Config struct {
	Interval time.Duration `yaml:"interval"` // how often the digest runs; default 10s
}

func (f *Feature) Init(h sdk.Host) error {
	f.cfg = Config{Interval: 10 * time.Second}
	if err := h.Config(&f.cfg); err != nil {
		return err
	}
	// ...
}
```

Rules:

- Use `yaml` tags. A key that the struct does not have stops the start of the program. A typo cannot turn a setting off without a message.
- A struct can have a `Validate() error` method. The kernel calls it after it reads the values.
- A secret has the type `sdk.SecretString`. In the file, you do not write the secret. You write `api_key_env: NAME` or `api_key_file: /path`. A literal secret in the file stops the start.

The features process reads `cmd/features/features.yaml`. The program has this file inside it. Two more sources come on top of it: a file that `FEATURES_CONFIG` names, and environment variables like `FEATURE_DIGEST__INTERVAL=5s`:

```yaml
features:
  digest:
    interval: 2s
```

To test a feature with a setting, give the setting to the test host:

```go
h := sdktest.New(t, f, sdktest.WithConfig(Config{Interval: 20 * time.Millisecond}))
```

## Step 2: Write the config of the kernel

The ready-made kernel also reads a YAML file. These are the layers. Each layer wins over the layers before it:

| # | Layer |
| --- | --- |
| 1 | The file inside the program |
| 2 | The file that `-config` or `KERNEL_CONFIG` names |
| 3 | Environment variables |
| 4 | Flags |

Make `kernel.yaml`:

```yaml
log:
  level: info
  format: json
  output: both
  file:
    path: ./logs/kernel.log
    max_size_mb: 10
    max_backups: 5
    compress: true
  audit_file: ./logs/audit.log

metrics:
  runtime: true

runners:
  stop_timeout: 10s
```

Check it:

```sh
$ kernelctl config check kernel.yaml
kernel.yaml is valid (config 88b93df7cca5)
```

The number is a hash of all the values. You can compare it between two servers.

## Step 3: Compile the file into the kernel

```sh
$ kernelctl build --config kernel.yaml -o ./kernel
built ./kernel: dev (config 88b93df7cca5)
```

The command builds the kernel with your file inside. It starts the new program with `-check-config`. If the config is not valid, it removes the program. Nothing in the source code changes.

To see each value and the layer that set it:

```sh
$ ./kernel -print-config | grep ^log
log.file.max_backups = 5	# embedded kernel.default.yaml
log.file.path = ./logs/kernel.log	# embedded kernel.default.yaml
log.level = info	# embedded kernel.default.yaml
```

Add `--seal` if the file must win over environment variables. A sealed program ignores them for the keys that the file sets. It still takes secrets and addresses from the environment.

To make the program smaller, add `--without`:

```sh
kernelctl build --config kernel.yaml --without mongodb,sqlite,kafka -o ./kernel
```

[Operate: Config file](/operate/config/) has the list of batteries that you can leave out, and the sizes.

## Step 4: Read the logs

Start the two programs as in chapter 12. The kernel writes to the screen and to `logs/kernel.log`, because `output: both`. Each line is JSON:

```sh
$ head -c 160 logs/kernel.log
{"time":"2026-12-18T23:21:04.308399+03:00","level":"WARN","msg":"KERNEL_ADMIN_TOKEN is deprecated: it holds every scope ...
```

The kernel rotates the file at 10 MB, keeps 5 old files and compresses them. The file has the mode `0640`. The audit log has the mode `0600`.

To change the level while the kernel runs:

```sh
$ curl -s -H "Authorization: Bearer $TOKEN" -XPUT -d '{"level":"debug"}' 127.0.0.1:8080/admin/log-level
{"level":"debug"}
```

The change is in the audit log. It does not survive a restart. Send `SIGHUP` to make the kernel open its log files again, for example after `logrotate`.

The admin API also shows the newest lines (kernel 1.8.0 and later). The token needs the scope `log:read`:

```sh
$ curl -s -H "Authorization: Bearer $TOKEN" "127.0.0.1:8080/admin/logs?level=warn&limit=20"
```

In development, the lines come from a buffer in memory (`KERNEL_LOG_BUFFER`, default 2000). With `KERNEL_ENV=production`, they come from the end of `logs/kernel.log`. The field `source` in the answer tells which.

[Operate: Logs](/operate/logging/) has all settings, the key names, and the masking of secrets.

## Step 5: Read the metrics

The kernel gives Prometheus metrics at `/metrics` on the admin address. A call needs a token with the scope `metrics`, or the token of an operator:

```sh
$ curl -s -H "Authorization: Bearer $TOKEN" 127.0.0.1:8080/metrics | grep fulfil | head -3
kernel_requests_total{feature="fulfil",op="paid",status="200"} 1
kernel_requests_total{feature="fulfil",op="paid",status="404"} 1
kernel_requests_total{feature="fulfil",op="reserve",status="200"} 2
```

You also get Go runtime and process metrics, the state of the runners (chapter 17), and `kernel_build_info` with the version and the config hash. With Postgres, you get the pool and the backlog of the outbox.

The folder `deploy/prometheus` of the kernel repository has a Prometheus config, 9 alert rules and a Grafana dashboard. `docker compose --profile prometheus up` starts Prometheus on port 9091 with them.

[Operate: Metrics](/operate/metrics/) has every metric, and the settings for the path, a separate address and the buckets.

## All options

| You want | Use |
| --- | --- |
| The name of a setting in the environment | `KERNEL_LOG_LEVEL`, `KERNEL_LOG_FILE`, `KERNEL_METRICS_PATH` and the others in the operate pages |
| One file for all servers, and a different file for one | Compile the first with `kernelctl build`. Give the second with `-config`. |
| The kernel in your own program | `config.Load` with `config.Embedded`, then `kernel.WithConfig`. See chapter 15. |
| To see the config of an embedded kernel | `GET /admin/catalog` shows `config` for each feature, with secrets as `***` |
