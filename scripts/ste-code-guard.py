#!/usr/bin/env python3
"""Fail when a fenced code block changes.

A rewrite for ASD-STE100 must not change one character inside a code block.

    python3 scripts/ste-code-guard.py origin/main   # compare the working tree with a git ref
    python3 scripts/ste-code-guard.py origin/main --allow content/upgrade.md

The script compares the code blocks of each changed page, in order.
A page that is new or deleted is not checked. A page with a block that
a person wants to change goes in --allow.
"""
import argparse, re, subprocess, sys

def blocks(text):
    out, cur, fence = [], None, None
    for line in text.split("\n"):
        s = line.strip()
        m = re.match(r"(```+|~~~+)", s)
        if cur is None:
            if m:
                cur, fence = [line], m.group(1)[:3]
        else:
            cur.append(line)
            if m and s.startswith(fence) and s.strip("`~") == "":
                out.append("\n".join(cur))
                cur = None
    if cur is not None:
        out.append("\n".join(cur))
    return out

def git(*a):
    return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base", help="git ref to compare with, for example origin/main")
    ap.add_argument("--allow", action="append", default=[], help="a page where code blocks may change")
    a = ap.parse_args()
    # The three-dot form compares with the point where this branch left the ref.
    changed = [p for p in git("diff", "--name-only", "--diff-filter=M", a.base + "...HEAD", "--", "content").split("\n") if p.endswith(".md")]
    dirty = [p for p in git("diff", "--name-only", "--diff-filter=M", "HEAD", "--", "content").split("\n") if p.endswith(".md")]
    bad = 0
    for p in sorted(set(changed + dirty)):
        if p in a.allow:
            continue
        old = blocks(git("show", f"{git('merge-base', a.base, 'HEAD').strip()}:{p}"))
        new = blocks(open(p, encoding="utf-8").read())
        if old == new:
            continue
        bad += 1
        print(f"{p}: the code blocks changed ({len(old)} before, {len(new)} now)")
        for i, (x, y) in enumerate(zip(old, new)):
            if x != y:
                print(f"  block {i + 1} differs, first line: {x.splitlines()[0]!r}")
                break
    if bad:
        sys.exit(1)
    print(f"ok: no code block changed in {len(set(changed + dirty))} changed page(s)")

if __name__ == "__main__":
    main()
