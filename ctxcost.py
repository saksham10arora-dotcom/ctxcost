#!/usr/bin/env python3
"""ctxcost: how much of your agent's context window does this directory eat?

Estimates token cost of files before you paste, attach, or index them into
an LLM agent. Zero dependencies."""

import argparse
import json
import os
import sys
from fnmatch import fnmatch

DEFAULT_IGNORES = [
    ".git/*", "node_modules/*", "__pycache__/*", ".venv/*", "venv/*",
    "dist/*", "build/*", "*.pyc", ".DS_Store", "*.lock", "*-lock.json",
    "*.min.js", "*.min.css", "*.map", "*.svg", "*.png", "*.jpg", "*.jpeg",
    "*.gif", "*.ico", "*.woff*", "*.ttf", "*.eot", "*.mp4", "*.zip",
    "*.gz", "*.pdf", "*.sqlite", "*.db",
]

WINDOWS = {
    "claude": 200_000,
    "gpt": 128_000,
    "gemini": 1_000_000,
}

CHARS_PER_TOKEN = 4.0


def load_ctxignore(root):
    rules = []
    path = os.path.join(root, ".ctxignore")
    if os.path.isfile(path):
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#"):
                    rules.append(line)
    return rules


def ignored(relpath, is_dir, rules):
    parts = relpath.split(os.sep)
    name = parts[-1]
    for rule in rules:
        clean = rule.rstrip("/")
        if "/" in clean:
            base = clean.split("/")[0]
            if any(fnmatch(p, clean) or p == base for p in parts):
                return True
        else:
            if fnmatch(name, clean) or (is_dir and name == clean):
                return True
            for p in parts:
                if fnmatch(p, clean):
                    return True
    return False


def iter_files(root, rules):
    if os.path.isfile(root):
        yield root, os.path.basename(root)
        return
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root)
        dirnames[:] = [d for d in dirnames]
        kept = []
        for d in dirnames:
            rel = os.path.normpath(os.path.join(rel_dir, d)) if rel_dir != "." else d
            if not ignored(rel + "/", False, rules):
                kept.append(d)
        dirnames[:] = kept
        for fname in sorted(filenames):
            rel = os.path.normpath(os.path.join(rel_dir, fname)) if rel_dir != "." else fname
            if ignored(rel, False, rules):
                continue
            yield os.path.join(dirpath, fname), rel


def count_tokens(text):
    try:
        import tiktoken
        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except Exception:
        return int(len(text) / CHARS_PER_TOKEN)


def scan(target, extra_rules=None, top=15):
    rules = DEFAULT_IGNORES + list(extra_rules or []) + load_ctxignore(
        target if os.path.isdir(target) else os.path.dirname(target) or "."
    )
    files = []
    skipped_binary = 0
    for path, rel in iter_files(target, rules):
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except OSError:
            continue
        if b"\x00" in raw[:4096]:
            skipped_binary += 1
            continue
        text = raw.decode("utf-8", errors="replace")
        files.append({
            "file": rel,
            "chars": len(text),
            "tokens_est": count_tokens(text) if len(text) < 400_000 else int(len(text) / CHARS_PER_TOKEN),
        })
    files.sort(key=lambda x: x["tokens_est"], reverse=True)
    total_chars = sum(f["chars"] for f in files)
    total_tokens = sum(f["tokens_est"] for f in files)
    return {
        "files_scanned": len(files),
        "binary_skipped": skipped_binary,
        "total_chars": total_chars,
        "tokens_est": total_tokens,
        "top": files[:top],
    }


def render(result, window_name, window_size):
    pct_window = result["tokens_est"] / window_size * 100 if window_size else 0
    bar_w = 24
    filled = min(bar_w, int(pct_window / 100 * bar_w))
    bar = "#" * filled + "-" * (bar_w - filled)

    lines = ["", "=" * 62, " CTXCOST", "=" * 62,
             f" files scanned         {result['files_scanned']}",
             f" total characters      {result['total_chars']:,}",
             f" estimated tokens      ~{result['tokens_est']:,}"]

    if window_size:
        lines.append(f" {window_name} window       [{bar}] {pct_window:.1f}%")

    lines.append("-" * 62)
    if result["top"]:
        longest = max(len(f["file"]) for f in result["top"])
        longest = min(longest, 44)
        lines.append(f" {'file'.ljust(longest)}  tokens")
        for f in result["top"]:
            name = f["file"]
            shown = name if len(name) <= longest else "..." + name[-(longest - 3):]
            lines.append(f" {shown.ljust(longest)}  {f['tokens_est']:>7,}")
    lines.append("=" * 62)

    if result["top"] and window_size and result["top"][0]["tokens_est"] > result["tokens_est"] * 0.25:
        lines.append(f" tip: '{result['top'][0]['file']}' alone is "
                     f"{result['top'][0]['tokens_est'] / max(result['tokens_est'], 1) * 100:.0f}%"
                     " of your total. Add it to .ctxignore?")
    lines.append("")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(
        description="Estimate how many tokens a directory costs an AI agent's context window.")
    ap.add_argument("target", nargs="?", default=".", help="file or directory to scan")
    ap.add_argument("--window", default="claude", help="claude | gpt | gemini | integer size")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--json", action="store_true", dest="json_out")
    args = ap.parse_args()

    if not os.path.exists(args.target):
        sys.exit(f"no such path: {args.target}")

    if args.window.isdigit():
        window_name, window_size = f"{args.window}-token", int(args.window)
    else:
        key = args.window.lower()
        if key not in WINDOWS:
            sys.exit(f"unknown window '{args.window}'. choose: {', '.join(WINDOWS)} or an integer")
        window_name, window_size = key, WINDOWS[key]

    result = scan(args.target, top=args.top)
    result["window"] = {"name": window_name, "size": window_size}
    print(json.dumps(result, indent=2) if args.json_out else render(result, window_name, window_size))


if __name__ == "__main__":
    main()
