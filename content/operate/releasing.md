---
title: "Releasing"
weight: 10
type: docs
---

This page is for the people who release the kernel. It tells how the release steps work and what to do when a check fails.

## How the modules are released

Each module has its own version and its own release pull request (made by release-please): `sdk`, `proto`, `kernel`, `adapters`, `client`, `conformance`, `cmd/kernelctl` and `cmd/kernel`.

The release of `cmd/kernel` has a tag (`cmd/kernel/v...`), but it has no binary. The release of the `kernel` module attaches the binary of `cmd/kernel` for Linux. Users install `kernelctl` with `go install github.com/gopcorn/kernel/cmd/kernelctl@latest`. They do not install the kernel with `go install`. See [Install the kernel program](/getting-started/#install-the-kernel-program).

Both programs must require **released** versions only, so that `kernelctl` installs and the kernel builds without a `go.work` file. This is why a release has steps in a fixed order:

1. `sdk` and `proto`.
2. `kernel`, `adapters`, `client` and `conformance`.
3. The pin bump: a pull request that makes `cmd/kernel` and `cmd/kernelctl` require the new versions.
4. `cmd/kernelctl`.

## Before you push

Your machine has a `go.work` file. It makes every module use the code next to it, so a wrong version in a `go.mod` file stays hidden. Run this to see what a user sees:

```sh
scripts/verify-pins.sh          # go vet in each library module, without go.work
scripts/verify-pins.sh --test   # and the tests
make hooks                      # run it before every git push
```

If a module fails, raise the version that it needs in its `go.mod`, for example `cd kernel && go get github.com/gopcorn/kernel/sdk@v1.4.0`.

## Release

```sh
scripts/release.sh        # a dry run: shows the plan
scripts/release.sh --go   # does it
```

The script goes through the open release pull requests in the order above. For each one it:

1. fixes a conflict in `.release-please-manifest.json` (`scripts/release-sync.sh`),
2. waits for the checks, and stops if one fails,
3. merges the pull request, then waits for the tag. It also waits for the Go proxy (library modules) or the kernel binary (the kernel).

Then it waits for the pin bump pull request, waits for its checks, and merges it. Last, it releases `cmd/kernelctl`. The script does not merge the release pull request of `cmd/kernel`. Merge it yourself after the pin bump.

## The pin bump

After a library module is released, the workflow `bump-pins` runs `scripts/bump-pins.sh`. It raises the pins in `cmd/kernel` and `cmd/kernelctl` to the newest released versions and opens the pull request `chore/bump-pins`. The check named `released` tests both programs with these pins. To make the same change by hand, run `scripts/bump-pins.sh`. To only see if a pin is behind, run `scripts/bump-pins.sh --check`. The nightly workflow runs the check too, so a release that no one followed up shows as a red check the next morning.

## When a check fails

| Check | What it means | What to do |
| --- | --- | --- |
| `released`, a library module | The module uses something that the released version of another module does not have | Raise the pin in its `go.mod` (see "Before you push") |
| `released`, `cmd/*` | The pins in `cmd/*` do not build | Run `scripts/bump-pins.sh` and push the result |
| `compat`: "no kernel release with a binary" | The newest kernel releases have no binary yet | Wait for the `release` workflow, then run the failed job again |
| `security`: dependency review skipped | The repository setting "Dependency graph" is off | Turn it on in the repository settings (Security) |
| A release pull request conflicts | The manifest changed after another release | `scripts/release-sync.sh <number>` |
