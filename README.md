# ctxcost

[![ci](https://github.com/saksham10arora-dotcom/ctxcost/actions/workflows/ci.yml/badge.svg)](https://github.com/saksham10arora-dotcom/ctxcost/actions/workflows/ci.yml)
![python](https://img.shields.io/badge/python-3.8%2B-blue)
![dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
![license](https://img.shields.io/badge/license-MIT-green)

**How much of your agent's context window does this repo eat?**

Context engineering starts with measurement. Before you `@-mention` a folder, attach a directory to an agent, or wire up a code-indexing MCP, know what it costs. ctxcost scans a tree, estimates tokens per file, and shows you exactly where the window goes.

```
$ ctxcost ./my-project --window claude
==============================================================
 CTXCOST
==============================================================
 files scanned         3
 total characters      23,753
 estimated tokens      ~5,937
 claude window        [------------------------] 3.0%
--------------------------------------------------------------
 file             tokens
 README.md         5,401
 src/app.py          273
 src/utils.py        263
==============================================================
 tip: 'README.md' alone is 91% of your total.
```

## Why

Agents fail quietly when contexts bloat: retrieval gets shallow, instructions get dropped, bills get silly. The fix everyone reaches for is smarter retrieval. The cheaper fix is knowing that your `package-lock.json` was eating 40% of the window before the agent even started thinking.

ctxcost is the measurement half of context engineering:

```bash
ctxcost .                        # what does this repo cost?
ctxcost docs/ --window gpt       # against a different window
ctxcost . --top 30               # more offenders
ctxcost . --json | jq '.tokens_est'
```

## Features

| Feature | Detail |
|---|---|
| Per-file token estimates | Sorted, ranked, with share-of-total tips |
| Window presets | `claude` (200k), `gpt` (128k), `gemini` (1M), or any integer |
| `.ctxignore` | gitignore-style rules; sane defaults skip lockfiles, minified bundles, venvs, media |
| Binary detection | Skips binaries instead of counting mojibake tokens |
| Accurate mode | Installs `tiktoken` and it's used automatically for real cl100k_base counts; otherwise a documented chars/4 estimate |
| JSON output | Pipe into scripts and CI gates |

## Install: copy one file

```bash
curl -O https://raw.githubusercontent.com/saksham10arora-dotcom/ctxcost/main/ctxcost.py
python3 ctxcost.py .
```

Optional exact tokenizer:

```bash
pip install tiktoken   # ctxcost picks it up if present
```

## CI gate: block context bombs

Fail a PR when someone adds a 90k-token file:

```yaml
- name: context budget check
  run: |
    python3 ctxcost.py src/ --json | python3 -c "
    import json, sys
    r = json.load(sys.stdin)
    assert r['tokens_est'] < 50_000, 'src/ exceeds agent context budget'
    "
```

## Honest limits

- Without tiktoken, estimates are chars/4. That is within ~15% for prose and code in English, and wildly wrong for CJK or base64 blobs (which you should ignore anyway).
- Token count is not the whole cost story: relevance matters more than size. Use this as a floor check, not a strategy.

## Pairs with

- [greeks](https://github.com/saksham10arora-dotcom/greeks): options math, same single-file ethos
- [backtest-audit](https://github.com/saksham10arora-dotcom/backtest-audit): statistical lie detector for backtests

MIT license.
