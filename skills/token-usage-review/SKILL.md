---
name: token-usage-review
description: Use when asked where coding-agent tokens or wall-clock time went, what the bottlenecks were, to run a daily or after-batch token review, to compare Claude Code and Codex usage, or to choose which model and effort level to use for a kind of work.
license: MIT
metadata:
  author: philipgierszal
  compatibility: Requires Git and Python 3.10+; reads local Claude Code transcripts (~/.claude/projects) and Codex session logs (~/.codex/sessions).
---

# Token Usage Review

Find out where the tokens went, what came out of them, and what to change next time. Read-only: the script never edits transcripts or repositories.

## 1. Run the report

```bash
python <skill-dir>/scripts/usage_report.py --hours 24 --repo <repo> [--repo <repo> ...]
```

- `--hours` sets the window (24 for a daily review; the length of the batch otherwise).
- `--match <text>` keeps only Claude transcripts whose path contains the text, such as a project name.
- `--repo` counts code, test and doc lines on each repository's checked-out branch, so tokens can be set against output.
- `--max-steps`, `--max-context` and `--budget` set the flag thresholds (defaults 100 steps, 200k context, 60M input tokens per run). They only mark runs in the report; they are not limits for a worker.

It prints Markdown: list-price value, the share spent re-reading context, subagent share, model mix, the most expensive runs, flags, Codex totals and lines changed.

## 2. Read it

Look at these, in order:

1. **Long runs.** Flagged runs over the step limit cost the most, because each step re-reads the whole context. Name the task and say how it should have been split.
2. **Big contexts.** A median above 200k means the session dragged a long history. One fresh session per task with a short brief fixes it.
3. **Expensive model on cheap work.** A subagent on Opus or Fable that only searched or read files should have been on a cheaper model. A verifier also only reads; its model is the owner's pick, not a finding. See [model and effort](references/model-and-effort.md).
4. **Read:write ratio.** Above 3:1 usually means re-reading the same files or auditing instead of building.
5. **Output.** Compare lines added with value spent. Deleted lines show churn; note what was thrown away and why.

Treat the numbers as estimates: list prices, not the bill, and line counts include formatting.

## 3. Report and learn

Write five to ten lines: total value, the top two or three causes with run names, and one or two concrete changes for the next batch. When the same cause shows up in two reports in a row, propose a one-line change to the project's agent instructions; don't edit them without the owner's yes.

Save the report where the owner asked (for example a dated file in a local reports folder named by topic and period, such as `token-usage-review-2026-12`, never by a ticket id). Never put transcript content, secrets or personal data in a repository.

## 4. Where the time went

Run it daily and after each batch, next to the token report:

```bash
python <skill-dir>/scripts/time_report.py ~/lane-results/*.jsonl [~/.claude/projects/<project>/*.jsonl] --since-hours 24
```

It reads `claude -p --output-format stream-json` files and Claude Code transcripts, charges every gap between two main-thread records to one bucket (model, each tool, Bash split into git push, tests, wait loops, ssh, Odoo RPC, gh, waiting on background work by kind, dead time between runs) and prints the top sinks, the longest single calls and waits, Bash timeouts and background tasks killed at exit. Name the top bucket and propose its removal; when the same bucket tops two reports, propose a one-line rule.
