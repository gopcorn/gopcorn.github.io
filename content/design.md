---
title: "Design decisions"
weight: 7
type: docs
---
- **Events for a switched-off feature.** A durable bus waits for a feature that is off. It does not skip the event.

  A missed `deposit.confirmed` event can leave the balance of a customer wrong for ever. A delayed event only arrives late. The cost is that rows pile up in the outbox while a feature is off. The monitoring in phase 13 must watch the count of unsent rows.
- **Event delivery is at least once.** An event handler can run more than once for the same event. A crash after delivery but before the kernel marks the row as sent causes this. A second subscriber that fails also causes this. So each handler must be idempotent: to handle the same event twice must do no harm. The usual way is to store the event id and skip repeats.

## Authentication and authorization

- **Scope names.** Scope names follow `feature:action`, for example `payments:refund` or `orders:read`. A name has 1 to 128 letters, digits and `_ . : - /`. So names from identity providers such as `api://x/Orders.Read` still fit. Matching is exact and case-sensitive.
- **Calls between features skip `Op.Requires`.** They also pass every `Access` level. The calling feature has already checked its own caller. To check again, each `Call` must carry the original caller. The cost is that a feature can act for a user who lacks a scope. So a feature that calls a scoped operation for a user must check that scope itself.
- **Operators are not exempt from `Requires`.** Staff status does not give every permission. A support agent who can refund holds `payments:refund`.
- **`Requires` is allowed only with `Access` User or Admin.** On a Public operation, anonymous callers can never pass it. An Internal operation only gets calls from features, which hold no scopes. Both cases are mistakes, so they stop startup.
- **Secrets for built-in request checks stay in the kernel.** An example is the HMAC check for webhooks. This is also true for features that run over the socket. So the secrets stay in one place and one process. A custom check that you write in a feature still runs in that feature.
- **API keys start in a file of SHA-256 hashes.** The kernel reads the file again on SIGHUP. If there are many partners, a table in the storage of the kernel can come later. The admin API manages the table.
- **The auth config file is YAML.** It is easier to read and to comment than JSON, for a file that people edit by hand. Decoding is strict. An unknown provider type or field stops startup. The cost is a YAML dependency in the module that loads the file.
- **The first provider that claims a request gives the only answer.** Sign-in providers claim a request by the shape of its credential. A rejected credential makes the caller anonymous. The next provider never tries it. If each provider tried in turn, a forged token could fall through to the weakest configured check.
- **The settings of a provider sit under a key named for its type.** The keys are `jwt:`, `api_key:`, `trusted_header:` and `bearer_token:`. There is no `type:` field beside the settings. Then strict decoding rejects a setting under the wrong type, with no extra code.
- **The HS256 minimum of 32 bytes applies to every way to supply the secret.** It does not apply only to `KERNEL_JWT_SECRET`.
- **The kernel never fetches JWKS keys while a request waits.** A token with an unknown key id is rejected. It also starts a background refresh, at most once for each `jwks_min_refresh`. The first requests after a key rotation can fail for the length of one fetch. In exchange, the identity provider never slows a request. A flood of bad tokens cannot reach the identity provider.
- **The kernel trusts the identity headers of a gateway only by the address of the connection.** It never uses `X-Forwarded-For` for this. It removes these headers from requests from any other address. A gateway identity is always an end user.
- **`kernelctl` depends on the `kernel` module.** So `kernelctl auth check` runs exactly the checks that the kernel runs at startup. A copy of the checks could drift.
- **Guards can only refuse.** A guard returns an error or nothing. It cannot change the caller.

  So a webhook check can never become a way to sign in. Every refusal is the same 401 `guard_failed`. The reason goes only to the debug log. So a caller cannot probe which check failed.
- **An operation has a list of guards (`Op.Guards`), and all of them must pass.** It does not have a single guard. So a callback can be held to an IP list and a key at the same time.
- **A feature sees only the headers that its operation lists.** An operation can never list `Authorization`, `Cookie` and `Proxy-Authorization`. They carry sign-in credentials. A feature that reads them could reuse the token of a caller.
- **Guards run after the access, scope and body-size checks.** They do not run for calls between features. This matches `Requires`.
- **Guard secrets name environment variables (`sdk.Secret`).** They support rotation through a `_PREVIOUS` variable. Built-in guards run in the kernel, also for socket features. So secrets stay in one process. Custom guards run where the feature is.
- **M-Pesa does not sign its callbacks.** So the documented pattern is an IP allow-list. You also confirm the payment through Daraja before you give value. The pattern does not use an HMAC check.
- **A policy file can only tighten.** It can raise the access level of an operation and add required scopes. It cannot lower access. It cannot remove the own scopes of a feature.

  It cannot touch an `Internal` operation. So a policy mistake can only lock people out. It can never let them in. The kernel refuses a rule that would loosen at load time and does not ignore it. So the operator learns that the rule had no effect.
- **A policy reload replaces the whole policy at once, or nothing.** The kernel refuses a file with any mistake and keeps the previous policy. A half-applied policy is harder to understand than either version.
- **Policy reloads go through the admin API (scope `policy:write`), not SIGHUP.** So the kernel audits each reload with the name of the admin token and the hash of the file.
- **The `feature` sign-in provider (plan phase 5) does not exist.** Suppose the `jwt`, `api_key`, `trusted_header` and `bearer_token` providers can cover every case. Then a provider that lets a feature mint identities, operators included, adds risk and has no use. Build it when a case appears that the other providers cannot cover.
- **Headers that sign-in reads are protected.** They are the `api_key` header and the `trusted_header` headers. No operation can list them or read them in a guard. The stock binary passes them to `kernel.WithProtectedHeaders`. Without this, a feature could read the raw API key of each caller, although the keys file holds only hashes.
- **Each guard sees only its own headers.** A custom guard also sees the headers of the operation. The header of a `StaticKey` guard carries the secret itself. So no handler or custom guard can read it. The kernel never forwards headers that only built-in guards read to a features process.
- **A call between features clears the HTTP headers and the address of the outer request from its context.** The context carries them to the operation that the request named. It carries them to no other operation.
- **The kernel lists the checks that it enforces when a features process connects.** The checks are `requires`, `headers` and `guards`. A features process refuses to start if its operations need a check that the kernel does not confirm. So a new feature on an old kernel never runs without its checks.
- **`KERNEL_ENV=production` is opt-in.** If the safe settings were the default, every existing deployment would break. The 1.0 compatibility policy does not allow this before a major release.

  With the setting, the binary refuses an unsafe setup and lists all the problems at once. Without it, nothing changes. The kernel refuses an unknown value. So a typo cannot switch the checks off.
- **The ready-made kernel does not read `KERNEL_ADMIN_TOKEN`.** One token with every scope and no expiry is not safe. The kernel reads its admin tokens from `KERNEL_ADMIN_TOKENS_FILE`. Each token in the file has scopes and can expire. The kernel refuses to start when `KERNEL_ADMIN_TOKEN` is set, so a forgotten variable cannot go unseen.
- **The kernel makes the socket file with mode 0600 from the first moment.** It sets the umask only for the `Listen` call. A chmod after `Listen` left a short time with the mode of the umask.

  After the kernel has started, a hello for a running feature replaces the feature in two cases only. In the first case, the new process reports the features socket of the owner (a redeploy). In the second case, the kernel cannot reach the owner. So the socket secret is the protection against a stranger who knows the path.
- **Production mode sets rate limits and an in-flight cap only when the operator left them empty.** The values are high (100:200 for each caller and operation, and 1000 in flight). The value `off` turns one off. A limit that is on by default for everyone would throttle existing traffic. In production mode, the operator has already chosen the stricter setup.
- **When the shared rate backend (Redis) fails, the kernel keeps limiting with its own counters by default.** If the kernel refused every request because a cache is down, a cache outage would become an API outage. The local counters still stop a flood, but less exactly. The kernel counts the failure (`kernel_rate_backend_failures_total`) and logs it at most every 30 seconds. Use `KERNEL_RATE_LIMIT_ON_FAILURE=closed` for a limit that must hold exactly.
- **A failed admin sign-in waits 250 ms, and at most 64 can wait at once.** The wait slows a person who guesses. A flood of bad tokens would hold one goroutine each for the whole wait. Over the cap, the kernel answers a failure at once. The failure still counts toward the block.
- **The MariaDB outbox is opt-in (`KERNEL_MARIADB_OUTBOX=on`) in its first release.** Production mode asks for it, or for `KERNEL_EVENTS=at-most-once`. The code is a twin of the Postgres outbox. But a durable event path decides whether a payment event is lost. The integration tests that prove it need a real MariaDB. The outbox becomes the default after it has run in CI and in a deployment.
- **The kernel derives the passwords of feature databases with HMAC-SHA256 from `KERNEL_MARIADB_SECRET`.** It does not encrypt and store them. A derived password needs no key management beyond the one secret.

  Nobody can read a password from the database. The cost is that every kernel must hold the secret. To change it, you must restart all kernels. Existing deployments keep stored passwords until you set the secret.
- **`sdk.Once` marks an event as handled in the same transaction as the writes of the handler.** A check before and a mark after would leave a window. In that window, a crash repeats the effect. The feature chooses the key, for example a deposit ID. The kernel gives events no ID of their own. A hash of the payload would merge two legitimate events that happen to be equal.
- **A call from one feature to a scoped operation of another stays allowed without the scope check.** See the first decision on this page. But the kernel now counts it and logs it once. To pass the original caller through every call would remove the risk. It is a breaking change, so it waits for the next major version.
- **A callback from a sender that cannot sign uses a URL that the kernel signs.** The URL, and not the sender, authenticates the callback. The sender only has to call the address that it got. So it needs no support, and the secret stays in the kernel.

  The cost is that the process that makes URLs needs the secret too. With a symmetric signature, there is no way around this. The other way is a new call between the features process and the kernel. That would add a proto change and a method to `sdk.Host` for every host.
- **A signed callback URL works once.** The kernel keeps the record after the handler answers with a status below 400, and not when the call arrives. If the kernel recorded on arrival, it would lose a payment when the first delivery failed and the provider retried. A reservation for the length of one request stops two copies that arrive together.

  A failed call frees the URL. A repeat of a handled URL gets 409 and not 401. The caller held a valid URL. A 4xx other than 401 tells a legitimate sender not to count it as a failed delivery.
- **The records are in the memory of one kernel by default.** A shared store is atomic across kernels, because a reservation is one `SET NX`. Use Redis with `KERNEL_CALLBACK_REPLAY=shared`.

  If the store fails, the kernel refuses the callback with 503. So a sender that retries is never ignored. The other choice is to let the call through. That would turn a failing cache into repeated payments.
- **The new `Callback` mark on an operation is optional.** Existing operations must keep starting. In the next major version, the mark becomes required. The kernel will then refuse any `Public` operation that has no authenticating guard and no mark.
- **`GuardRequest.Path` and `Query` are set for guards that run in the kernel.** A custom guard in a features process behind the socket gets them empty. To send them needs new proto fields. A signed URL carries a token that a features process does not need to see.
- **`AllowIPs` still ignores `X-Forwarded-For`.** We left out trust in that header behind a proxy on purpose (phase 2b, option D). A wrong list lets anyone spoof an address. The allow-list belongs in the proxy.


## Runners

The kernel supervises a feature that implements `Run(ctx) error` (`sdk.Runner`). These are the choices:

- **Start after every `Init`, before `/readyz` says ready.** A runner can call other features, so all of them must be loaded. A runner that must be connected before traffic arrives says so with `RequireReady` and `sdk.Ready`. The default does not hold traffic back. A slow broker must not take the HTTP side of the feature down.
- **Cancel, then wait.** `Drain` cancels every context at once. The kernel waits for `Run` to return only after the servers have stopped. It waits for each runner for its stop timeout. The kernel logs a runner that does not return and leaves it behind. So shutdown never blocks for ever, and the leftover goroutine dies with the process.
- **The feature switch owns the runner.** The kernel looks at the switch every 250 ms. When the switch is off, the kernel cancels the context and keeps the runner stopped. When it is on, the kernel starts the runner again. So you can stop a bad consumer with the switch, without a deploy.

  In a features process, the runner asks the kernel (`FeatureEnabled`, at most once a second). It keeps the last answer if the kernel cannot be reached. So a kernel restart does not stop workers.
- **The return value says what to do, not a flag.** `nil` is a deliberate stop. An error or a panic is a failure.

  `sdk.Fatal` is a failure that a restart cannot fix. Restart pauses double, with jitter. A run that stayed up for `stable_after` forgets the history. So a runner that fails once a day does not pay for last week.
- **A failed runner is not ready.** A `failed` runner means that the process cannot do its job, and a load balancer must know. A runner that only backs off does not fail readiness, because it will try again.
- **Several kernels run several copies.** There is no leader election. Work that must run once needs a lock of its own. An exclusive-runner helper is a possible later addition.
- **Events have no id.** So a runner that consumes from an outside queue must make its own work idempotent (`sdk.Once`).
- **State reaches the kernel by report, not by stream.** A features process sends its runner states every 2 seconds (`ReportRunners`). The kernel marks a silent process `unknown` after 15 seconds. It does not fail readiness for it, because the kernel cannot tell a restart from a crash.


## Workflows

Features declare workflows with `h.Workflow`. The kernel runs them on a workflow engine. The ready-made kernel uses Temporal. These are the choices:

- **The sdk knows no Temporal.** `sdk.WorkflowContext` is an interface (`Call`, `Sleep`, `WaitSignal`, `Now`, `ID`). `adapters/temporal` implements it with `workflow.ExecuteActivity`, `workflow.Sleep` and signal channels. Feature tests use the in-memory engine of `sdktest`. The price is a small surface: no queries, child workflows or versioning. We can add them later without a break for features.
- **Workflow code runs where it is declared.** Temporal replays workflow code. So the code must be in a process that has the functions. A feature in the kernel runs on the worker of the kernel. A feature in a features process runs on a worker of that process (`client.Config.Workflows`).

  Starting, signalling and describing are different. They work from any process, over the socket, when the process has no engine. The calls are `WorkflowStart`, `WorkflowSignal` and `WorkflowDescribe`. The hello reply lists `workflows`, so a process can tell whether the kernel has an engine.

  The other direction also works: the admin API can list, show, signal and end workflows. A process that runs an engine says `workflow_engine` in its hello. The kernel then calls `EngineList`, `EngineDescribe`, `EngineSignal` and `EngineTerminate` on its Features server.
- **Exclusive-runner locks live in the kernel.** A features process takes the lock of an exclusive runner with `TryLock`, `KeepLock` and `Unlock` on the kernel. The kernel holds the lease with its own Locker (Postgres, Redis or memory). It frees the lease when `KeepLock` stops for the ttl. A process can lock only `runner:<its feature>/…`. The hello reply lists `locks`.
- **One activity runs every step.** A step is `kernel.step` with the declaring feature, the target feature, the operation and the body. The activity calls the `StepFunc` of the kernel. `StepFunc` is `Dispatch` as an internal call from the declaring feature. So the timeout, limits, breaker, metrics, tracing and the feature switch all apply. Nothing in the workflow path can bypass them.

  A step skips `Requires`, as every call between features does. A feature that acts for a user checks the scope itself.
- **Retry by status.** The kernel retries 5xx, 408 and 429 with backoff (10 attempts by default). Other 4xx are refusals, and they fail at once. A feature that is off answers 503. So a workflow waits for it to come back and does not fail.
- **Steps are at least once, so they get a key.** `Request.Key` is `wf:<workflow id>:<activity id>`. It is the same for every attempt of one step.
- **Event triggers cannot invent ids.** Events have no id (see above). `IDFrom` reads the id from the payload. Then the `REJECT_DUPLICATE` reuse policy of Temporal makes a repeated event harmless, also after the workflow finished. Without `IDFrom`, the id is a hash of the payload.
- **The engine is a runner.** It connects in `Run`. A failed connection is an ordinary runner failure, and the kernel retries it with backoff.

  A missing TLS file is `Fatal`. `/readyz` includes the connection of the engine (`workflows`). So a kernel without Temporal is not ready. This is right when workflows are part of what the kernel does.
- **Production needs TLS to Temporal.** Workflow input and output cross the connection.


## Config, logging and metrics

- **Layers, lowest first.** The layers are the file compiled into the binary, the file that `-config` or `KERNEL_CONFIG` names, environment variables, and flags. Every value has a source, and `-print-config` shows it.

  The environment stays above files. So an operator can always override a deployed file in an emergency. A *sealed* build (`kernelctl build --seal`) turns this off for the keys that it sets. It is for people who want a binary that nobody can change from outside. Secrets and addresses are exempt from sealing. A sealed binary still needs its database password and its listen address.
- **YAML, strict.** There is one format. Comments are allowed. There are no surprises with types. An unknown key is an error, so a typo cannot silently turn a setting off. Durations are `30s`.
- **Secrets never sit in the file.** A key that holds a secret is `X_env: NAME` or `X_file: /path`. The kernel refuses a literal value at load time. A key such as `audit_file` keeps its meaning. The rewrite looks at the target struct (is there a field `audit`?) and not at the suffix. `sdk.SecretString` prints as `***` in logs and `-print-config`.
- **A feature reads only its own section (`features.<name>`).** It uses `h.Config`. The kernel decodes the section strictly and validates it with `Validate()`. A feature cannot see the section of another feature or the section of the kernel. In the admin catalog of an embedded kernel, the effective values show with secrets hidden. A features process keeps its own config, and the kernel does not see it.
- **Config compiled into the binary uses `go build -overlay`.** So the file in the repository does not change, and the build needs no generated source. `kernelctl build` runs the new binary with `-check-config` before it reports success.
- **Logs are `slog`.** We wrote the rotator ourselves (size, age, count, gzip, `SIGHUP` reopen). So the kernel has no logging dependency. It is small, and it has tests for the cases that lose lines.

  The level is a `slog.LevelVar` that the admin API changes (`PUT /admin/log-level`, audited). Every line carries the request id, and the trace id when there is one. Masking by key name (`redact`) is a safety net. It is not a licence to log secrets.
- **We write the metrics text ourselves.** The kernel has about 20 families of its own, and they do not need a client library. The kernel module imports only `sdk`. Anything else joins through `MetricsSource` (`WritePrometheus(io.Writer)`). The Go runtime and process metrics come from `adapters/prometheus` (the official client library). The adapters give the pool and outbox numbers.

  If two sources write the same name, the kernel drops it from the later source and logs it once. Prometheus rejects a scrape with a repeated `TYPE`. Labels are bounded. Unknown operations count under `_unmatched`, so callers cannot grow the series.
- **The kernel caches outbox numbers for 5 seconds.** The scrape must not add load to the database that it reports about. A failed read shows as `kernel_outbox_ok 0`. It does not fail the scrape.
