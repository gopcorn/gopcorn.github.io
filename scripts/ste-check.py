#!/usr/bin/env python3
"""Check the prose of the docs against the testable rules of ASD-STE100.

    python3 scripts/ste-check.py                    # all pages, full report
    python3 scripts/ste-check.py --summary          # one table with the numbers
    python3 scripts/ste-check.py content/design.md  # some pages
    python3 scripts/ste-check.py --strict           # exit 1 if there is an error

This script finds what a script can find: long sentences, long paragraphs,
semicolons, contractions, Latin abbreviations, words from scripts/ste-words.txt,
and a hint for the passive voice. It cannot check the full STE dictionary or
the meaning of a sentence. A person reads each page for that.

A finding is an error or a warning. Only an error fails --strict.
To keep a rare exception, put this on the line before the text, or at the end of the line:

    <!-- ste-ignore: the reason -->
"""
import argparse, os, re, sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMIT = {"step": 20, "description": 25}
MAX_SENTENCES = 6

def load_words():
    rules = []
    path = os.path.join(ROOT, "scripts", "ste-words.txt")
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=>" not in line:
            continue
        bad, good = [x.strip() for x in line.split("=>", 1)]
        rules.append((re.compile(r"\b" + re.escape(bad) + r"\b", re.I), bad, good))
    return rules

WORDS = load_words()

class Block:
    def __init__(self, kind, line, text):
        self.kind, self.line, self.text = kind, line, text

def clean_inline(t):
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)            # images
    t = re.sub(r"`[^`]*`", "CODE", t)                       # inline code is one word
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)          # links keep their text
    t = re.sub(r"<https?://[^>]*>", "URL", t)
    t = re.sub(r"https?://\S+", "URL", t)
    t = re.sub(r"<[^>]+>", "", t)                           # html tags
    t = re.sub(r"[*_]{1,3}([^*_]+)[*_]{1,3}", r"\1", t)     # bold and italic
    t = re.sub(r"\{\{[<%].*?[>%]\}\}", "", t)               # shortcodes
    return re.sub(r"\s+", " ", t).strip()

def parse(path):
    """Return the prose blocks of one page and the raw lines."""
    raw = open(path, encoding="utf-8").read().split("\n")
    blocks, cur = [], None
    in_front = in_code = False
    fence = ""
    ctx = "description"      # "step" inside a numbered item

    def flush():
        nonlocal cur
        if cur and cur.text.strip():
            blocks.append(cur)
        cur = None

    i = 0
    if raw and raw[0].strip() == "---":
        in_front = True
        i = 1
    while i < len(raw):
        line, n = raw[i], i + 1
        i += 1
        s = line.strip()
        if in_front:
            if s == "---":
                in_front = False
                continue
            m = re.match(r"(title|description)\s*:\s*(.*)$", s)
            if m:
                blocks.append(Block("title", n, m.group(2).strip().strip("\"'")))
            continue
        m = re.match(r"(```+|~~~+)", s)
        if m:
            if not in_code:
                in_code, fence = True, m.group(1)[:3]
                flush()
            elif s.startswith(fence):
                in_code = False
            continue
        if in_code:
            continue
        if not s:
            flush()
            continue
        if s.startswith("<!--"):
            flush()
            continue
        if s.startswith("{{<") or s.startswith("{{%"):
            flush()
            for key in ("title", "subtitle"):
                m = re.search(key + r'="([^"]*)"', s)
                if m:
                    blocks.append(Block("description", n, m.group(1)))
            continue
        if s.startswith("#"):
            flush()
            blocks.append(Block("heading", n, s.lstrip("#").strip()))
            continue
        if s.startswith("|"):
            flush()
            if re.match(r"^\|[\s:|-]+\|?$", s):
                continue
            for cell in s.strip("|").split("|"):
                if cell.strip():
                    blocks.append(Block("description", n, cell.strip()))
            continue
        indent = len(line) - len(line.lstrip())
        m = re.match(r"(\d+)[.)]\s+(.*)", s)
        b = re.match(r"[-*+]\s+(.*)", s)
        if m and indent < 3:
            flush()
            ctx = "step"
            cur = Block("step", n, m.group(2))
        elif m and indent >= 3:
            flush()
            cur = Block("step", n, m.group(2))
        elif b:
            flush()
            cur = Block("description" if indent >= 2 or ctx != "step" else "description", n, b.group(1))
        elif s.startswith(">"):
            body = s.lstrip("> ").strip()
            if cur and cur.kind == "quote":
                cur.text += " " + body
            else:
                flush()
                cur = Block("quote", n, body)
        else:
            if cur is None:
                if indent < 3:
                    ctx = "description"
                cur = Block(ctx if indent >= 3 and ctx == "step" else ("description" if indent < 3 else ctx), n, s)
            else:
                cur.text += "\n" + s
    flush()
    for b in blocks:
        if b.kind == "quote":
            b.kind = "description"
    return blocks, raw

ABBR = re.compile(r"\b(e\.g\.|i\.e\.|etc\.|vs\.|cf\.|viz\.)", re.I)
CONTR = re.compile(r"\b\w+(n't|'re|'ve|'ll|'m|'d)\b|\b(it's|that's|there's|let's|here's|what's|who's)\b", re.I)
PASSIVE = re.compile(r"\b(is|are|was|were|be|been|being)\s+(\w+ed|known|made|given|shown|written|done|set|sent|kept|taken|read|seen|built|left|lost|chosen|run|found|held|put|used)\b", re.I)
SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"(])|\n\s*\n")

def sentences(text):
    text = clean_inline(text.replace("\n", " "))
    return [x.strip() for x in SPLIT.split(text) if x.strip()]

def words_in(sentence):
    return [w for w in sentence.split() if re.search(r"\w", w)]

def ignored(raw, line):
    for k in (line, line - 1):
        if 1 <= k <= len(raw) and re.search(r"ste-ignore:\s*\S", raw[k - 1]):
            return True
    return False

def check(path):
    """Return (findings, stats). A finding is (line, level, rule, message)."""
    blocks, raw = parse(path)
    out = []
    stats = dict(sentences=0, words=0, over20=0, over25=0, passive=0, errors=0, warnings=0)
    for b in blocks:
        if ignored(raw, b.line):
            continue
        if b.kind == "heading":
            sents = [clean_inline(b.text)]
            limit = None
        else:
            sents = sentences(b.text)
            limit = LIMIT["step" if b.kind == "step" else "description"]
        raw_text = b.text
        plain = clean_inline(raw_text.replace("\n", " "))
        for sent in sents:
            n = len(words_in(sent))
            if b.kind != "heading":
                stats["sentences"] += 1
                stats["words"] += n
                stats["over20"] += n > 20
                stats["over25"] += n > 25
            if limit and n > limit:
                out.append((b.line, "error", "length", f"{n} words in a {b.kind} (limit {limit}): {sent[:70]}..."))
            if PASSIVE.search(sent) and b.kind != "heading":
                stats["passive"] += 1
                out.append((b.line, "warning", "passive", f"possible passive: {sent[:70]}..."))
            if re.search(r"\bshould\b", sent, re.I):
                out.append((b.line, "warning", "should", f"use must or can, not should: {sent[:60]}..."))
        if b.kind != "heading" and len(sents) > MAX_SENTENCES:
            out.append((b.line, "error", "paragraph", f"{len(sents)} sentences in one paragraph (limit {MAX_SENTENCES})"))
        if ";" in plain.replace("&amp;", "").replace("&lt;", "").replace("&gt;", ""):
            out.append((b.line, "error", "semicolon", "semicolon: write two sentences"))
        for m in CONTR.finditer(plain):
            if not re.search(r"\b\w+'s\b", m.group(0)) or m.group(0).lower() in ("it's", "that's", "there's", "let's", "here's", "what's", "who's"):
                out.append((b.line, "error", "contraction", f"contraction: {m.group(0)}"))
        for m in ABBR.finditer(plain):
            out.append((b.line, "error", "latin", f"Latin abbreviation: {m.group(0)}"))
        for rx, bad, good in WORDS:
            if rx.search(plain):
                out.append((b.line, "error", "word", f"'{bad}' => {good}"))
    stats["errors"] = sum(1 for f in out if f[1] == "error")
    stats["warnings"] = sum(1 for f in out if f[1] == "warning")
    return sorted(set(out)), stats

def pages(args):
    if args:
        return [os.path.relpath(a, ROOT) if os.path.isabs(a) else a for a in args]
    found = []
    for d, _, files in os.walk(os.path.join(ROOT, "content")):
        for f in files:
            if f.endswith(".md"):
                found.append(os.path.relpath(os.path.join(d, f), ROOT))
    return sorted(found)

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--summary", action="store_true", help="print one line for each page and the totals")
    ap.add_argument("--strict", action="store_true", help="exit 1 if there is an error")
    ap.add_argument("--no-warnings", action="store_true", help="hide warnings")
    a = ap.parse_args()
    os.chdir(ROOT)
    total = defaultdict(int)
    rows = []
    failed = False
    for p in pages(a.files):
        if not os.path.exists(p):
            continue
        finds, st = check(p)
        for k, v in st.items():
            total[k] += v
        rows.append((p, st))
        if st["errors"]:
            failed = True
        if not a.summary:
            for line, level, rule, msg in finds:
                if level == "warning" and a.no_warnings:
                    continue
                print(f"{p}:{line}: {level}: [{rule}] {msg}")
    if a.summary or True:
        print()
        print(f"{'page':44} {'sent':>5} {'words':>6} {'>20':>4} {'>25':>4} {'err':>4} {'warn':>5}")
        for p, st in sorted(rows, key=lambda r: -r[1]["errors"]):
            if a.summary and not st["errors"] and not st["warnings"]:
                continue
            print(f"{p[8:]:44} {st['sentences']:5} {st['words']:6} {st['over20']:4} {st['over25']:4} {st['errors']:4} {st['warnings']:5}")
        avg = total["words"] / max(1, total["sentences"])
        print(f"{'TOTAL (' + str(len(rows)) + ' pages)':44} {total['sentences']:5} {total['words']:6} {total['over20']:4} {total['over25']:4} {total['errors']:4} {total['warnings']:5}")
        print(f"average sentence: {avg:.1f} words; errors: {total['errors']}; warnings: {total['warnings']}")
    if a.strict and failed:
        sys.exit(1)

if __name__ == "__main__":
    main()
