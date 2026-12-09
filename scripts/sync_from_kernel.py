#!/usr/bin/env python3
"""Make the pages of this site from Docs.md in the kernel repository.

Usage (from the root of this repository):

    python3 scripts/sync_from_kernel.py ../kernel

The script:

- splits Docs.md into pages: getting started and the guides,
- changes the links between sections into links between pages,
- writes content/versions.md from the newest release tag of each module.

Do not edit the generated pages by hand. Edit Docs.md in the kernel
repository, then run this script again. The home page (content/_index.md) and
the reference (content/reference/, a tutorial) are not generated: edit them
here, and keep them in step with each release of the kernel.
"""

import os
import re
import subprocess
import sys

GENERATED = "<!-- Generated from Docs.md in github.com/gopcorn/kernel by scripts/sync_from_kernel.py. Do not edit. -->"

# Each page: the heading in Docs.md where it starts, its file, title and weight.
# A page ends where the next page starts. A file of None skips the section:
# the reference of the site is a tutorial that is written by hand.
PAGES = [
    ("## Ways to use the kernel", "options.md", "Ways to use the kernel", 1),
    ("## Quick start", "getting-started.md", "Getting started", 2),
    ("## Guides", "guides/_index.md", "Guides", 2),
    ("## Guide 1: one feature", "guides/one-feature.md", "Guide 1: one feature", 1),
    ("## Guide 2: two features that call each other", "guides/two-features.md", "Guide 2: two features that call each other", 2),
    ("## Guide 3: a project with interconnected features and services", "guides/services.md", "Guide 3: a project with services", 3),
    ("## Reference", None, "Reference", 3),
    ("## 1. Concepts", None, "Concepts", 1),
    ("## 2. Modules and installation", None, "Modules and installation", 2),
    ("## 3. Write a feature", None, "Write a feature", 3),
    ("## 4. Run the kernel", None, "Run the kernel", 4),
    ("## 5. Call it over HTTP", None, "Call it over HTTP", 5),
    ("## 6. Storage, cache and events", None, "Storage, cache and events", 6),
    ("## 7. Calls between features", None, "Calls between features", 7),
    ("## 8. Run features in a separate process", None, "Run features in a separate process", 8),
    ("## 9. Admin API", None, "Admin API and dashboard", 9),
    ("## 10. Test your feature", None, "Test your feature", 10),
    ("## 11. Reference", None, "SDK and status codes", 11),
]

# Where links into the skipped reference sections of Docs.md go on this site.
# A heading that is not here goes to the start of the reference.
REFERENCE_LINKS = {
    "1-concepts": "/reference/",
    "what-happens-on-every-call": "/reference/",
    "2-modules-and-installation": "/versions/",
    "3-write-a-feature": "/reference/first-feature/",
    "scopes": "/reference/sign-in/",
    "guards-webhooks-and-callbacks": "/reference/guards/",
    "register-a-feature": "/reference/first-feature/#all-options",
    "4-run-the-kernel": "/reference/embedded/",
    "options": "/reference/quick-reference/#kernel-options",
    "the-ready-made-binary": "/reference/separate-process/",
    "sign-in": "/reference/sign-in/",
    "5-call-it-over-http": "/reference/quick-reference/#http",
    "6-storage-cache-and-events": "/reference/postgres/",
    "store-keyvalue-for-each-feature": "/reference/store/",
    "postgres-schema-migrations-transactions": "/reference/postgres/#your-own-sql-tables-and-migrations",
    "cache-key-spaces": "/reference/cache/",
    "events-bus": "/reference/events/",
    "message-brokers-rabbitmq-kafka": "/reference/events/#other-brokers",
    "select-storage-and-brokers": "/reference/postgres/#other-storage",
    "7-calls-between-features": "/reference/calls/",
    "8-run-features-in-a-separate-process": "/reference/separate-process/",
    "put-the-kernel-in-your-program-instead": "/reference/embedded/",
    "operations-limits-breakers-health-metrics-traces-and-audit": "/reference/production/",
    "9-admin-api": "/reference/control/#the-admin-api",
    "dashboard": "/reference/control/#step-6-use-the-dashboard",
    "policy-file": "/reference/control/#step-3-use-the-policy-file",
    "tenants-rollouts-and-versions": "/reference/control/#order-of-decisions",
    "10-test-your-feature": "/reference/testing/",
    "11-reference": "/reference/quick-reference/",
    "status-codes": "/reference/quick-reference/#status-codes",
}

MODULES = [
    ("sdk", "github.com/gopcorn/kernel/sdk", "Write features. Features import only this module."),
    ("kernel", "github.com/gopcorn/kernel/kernel", "Build the kernel in your own program (the embedded kernel). The package `kernel/auth` reads sign-in configs."),
    ("adapters", "github.com/gopcorn/kernel/adapters", "Connect to storage, a cache, brokers and tracing."),
    ("client", "github.com/gopcorn/kernel/client", "Run your features in their own process, next to the ready-made kernel."),
    ("conformance", "github.com/gopcorn/kernel/conformance", "Test a kernel build."),
    ("proto", "github.com/gopcorn/kernel/proto", "Read and write the messages between the kernel and a features process."),
    ("cmd/kernelctl", "github.com/gopcorn/kernel/cmd/kernelctl", "Make projects and features, start the kernel and your features for development, and control a running kernel."),
]

FENCE = re.compile(r"^\s*(```|~~~)")


def slug(text):
    """The heading ID that Hugo (and GitHub) make from a heading."""
    s = text.strip().lower()
    s = re.sub(r"[^\w\- ]", "", s)
    return s.replace(" ", "-")


def url_of(path):
    """The URL of a content file."""
    p = path[:-3]
    if p.endswith("_index"):
        p = p[: -len("_index")]
    return "/" + p.rstrip("/") + "/" if p else "/"


def split(lines):
    starts = []
    for i, line in enumerate(lines):
        for head, *rest in PAGES:
            if line.rstrip() == head:
                starts.append((i, head, *rest))
    if len(starts) != len(PAGES):
        found = {s[1] for s in starts}
        missing = [p[0] for p in PAGES if p[0] not in found]
        sys.exit("These headings are not in Docs.md: %s" % missing)
    starts.sort()
    out = []
    for n, (i, head, path, title, weight) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(lines)
        out.append((path, title, weight, lines[i + 1 : end]))
    return out, starts


def anchors(pages, starts):
    """Map each heading ID in Docs.md to its new link."""
    links = {}
    for (_, head, path, _, _) in starts:
        if path is None:
            links[slug(head.lstrip("# "))] = REFERENCE_LINKS.get(slug(head.lstrip("# ")), "/reference/")
        else:
            links[slug(head.lstrip("# "))] = url_of(path)
    for path, _, _, body in pages:
        fenced = False
        for line in body:
            if FENCE.match(line):
                fenced = not fenced
                continue
            m = re.match(r"^(#{2,6}) (.+)$", line)
            if m and not fenced:
                target = REFERENCE_LINKS.get(slug(m.group(2)), "/reference/") if path is None else url_of(path) + "#" + slug(m.group(2))
                links.setdefault(slug(m.group(2)), target)
    return links


def convert(body, links):
    out, fenced = [], False
    for line in body:
        if FENCE.match(line):
            fenced = not fenced
            out.append(line)
            continue
        if not fenced:
            m = re.match(r"^(#{3,6}) (.+)$", line)
            if m:  # one level up: the page title is the first level
                line = m.group(1)[1:] + " " + m.group(2)

            def fix(mm):
                target = mm.group(1)
                if target not in links:
                    sys.exit("A link points to a heading that does not exist: #" + target)
                return "](" + links[target] + ")"

            line = re.sub(r"\]\(#([^)]+)\)", fix, line)
        out.append(line)
    text = "\n".join(out).strip()
    text = re.sub(r"\n---\s*$", "", text).strip()  # the rule between sections
    return text + "\n"


def write(root, path, title, weight, text):
    full = os.path.join(root, "content", path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    front = '---\ntitle: "%s"\nweight: %d\ntype: docs\n---\n\n%s\n\n' % (title, weight, GENERATED)
    with open(full, "w", encoding="utf-8") as f:
        f.write(front + text)


def versions(kernel, root):
    subprocess.run(["git", "-C", kernel, "fetch", "-q", "--tags", "origin"], check=False)
    rows, installs = [], []
    for name, imp, use in MODULES:
        tags = subprocess.run(["git", "-C", kernel, "tag", "--list", name + "/v*"], capture_output=True, text=True, check=True).stdout.split()
        if not tags:
            sys.exit("No release tag for " + name)
        newest = max(tags, key=lambda t: tuple(int(x) for x in t.rsplit("/v", 1)[1].split("-")[0].split(".")))
        ver = newest.rsplit("/", 1)[1]
        release = "https://github.com/gopcorn/kernel/releases/tag/" + newest
        rows.append("| `%s` | [%s](%s) | %s |" % (name, ver, release, use))
        installs.append(("go install %s@%s" if name.startswith("cmd/") else "go get %s@%s") % (imp, ver))
    text = """The kernel repository has several Go modules. Each module has its own version and releases. This table shows the newest release of each module.

| Module | Version | You use it to |
| --- | --- | --- |
%s

To install these versions, use the command for each module that you need:

```sh
%s
```

To get the newest release at a later time, use `@latest` in place of the version.

## The ready-made kernel

The ready-made `kernel` program (`cmd/kernel`) is not a module that you import. You install it, and you set it with environment variables:

```sh
go install github.com/gopcorn/kernel/cmd/kernel@latest
```

Its version is the version of the `kernel` module that it was built with. A binary that you install with `go install` shows `dev` for `kernel -version`. The release binaries for Linux show their version number. See [Run the two programs yourself](/reference/separate-process/).

## Minimum versions

| You use | You need |
| --- | --- |
| Scopes, guards, the sign-in config (`kernel/auth`) and the policy file | `sdk` v0.1.3, `kernel` v0.1.2, `client` v0.1.3 and `kernelctl` v0.1.1, or later |
| The dashboard and `GET /admin/whoami` | `kernel` v0.1.3 or later |
| A first Kafka publish to a new topic without errors | `adapters` v0.1.2 or later |
| An `sdk.Err` from `Validate` that keeps its status | `sdk` v0.1.4 or later |
| Versions of features in a separate process | `client` v0.1.4 or later |
| Generated files that are `gofmt`-clean | `kernelctl` v0.1.2 or later |
| SQL, typed calls and traces in a features process; the default project layout; `kernelctl dev`; the ready-made kernel with `-expect` set automatically | `sdk` v0.1.5, `proto` v0.1.3, `kernel` v0.1.4, `client` v0.1.5, `adapters` v0.1.3 and `kernelctl` v0.1.3, or later |

> **NOTE:** You cannot install `client` v0.1.1, because it requires an `sdk` version that was not published. Use v0.1.2 or later.

> **NOTE:** Before version 1.0, a minor release can change the API. Read the change log of each module before you upgrade.

## Change logs

Each module has a change log in the kernel repository, for example [`kernel/CHANGELOG.md`](https://github.com/gopcorn/kernel/blob/main/kernel/CHANGELOG.md). All releases are on the [releases page](https://github.com/gopcorn/kernel/releases).
""" % ("\n".join(rows), "\n".join(installs))
    write(root, "versions.md", "Versions", 4, text)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    kernel = sys.argv[1]
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(kernel, "Docs.md"), encoding="utf-8") as f:
        lines = f.read().split("\n")
    pages, starts = split(lines)
    links = anchors(pages, starts)
    for path, title, weight, body in pages:
        if path is not None:
            write(root, path, title, weight, convert(body, links))
    versions(kernel, root)
    print("wrote %d pages and versions.md" % len([p for p in pages if p[0] is not None]))


if __name__ == "__main__":
    main()
