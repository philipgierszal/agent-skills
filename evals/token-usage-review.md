# token-usage-review: evaluation record

## 2026-11-14, first real run

- Ran `usage_report.py` over a 24-hour and a 120-hour window of one workstation's Claude Code transcripts (about 160 transcripts, 15,800 steps) and its Codex logs, with line counts from four repositories.
- Run time under 3 seconds. Totals matched an earlier one-off analysis of the same transcripts within a few percent. The remaining gap comes from Opus 5.5's cache-read price ($0.20, 5% of input) replacing the earlier flat 10% weight.
- The flags named the runs a human review had already singled out: long slice subagents, a main session over 300 steps, and read-only subagents on Opus.
- Limits: list prices, not the bill; Haiku 5.5's cache-read price is estimated; line counts include formatting and generated files; Codex sessions are counted by file modification time.

Unit tests (`tests/test_usage_report.py`) cover only the pure functions: tool classification, price lookup and cost. Parsing is checked by running the script on real logs, not on invented transcripts.

## 2026-12-23, model picks in one place

- The guide named a cheaper model for checking a diff, against the owner's current pick. It now points to the picks' one home and keeps the reasons; report step 3 no longer counts a verifier on its picked model as waste. The script and its flags are unchanged, so a read-only verifier is still flagged and has to be read with that note.
- Checked by `tests/test_agent_instructions.py`; no new run on real logs.

## Codex window regression

On a real checkout with a session spanning the lower bound, use
`--hours 36 --codex-project CHECKOUT_FOLDER`. Compare the aggregate to
timestamp-filtered unique response IDs in [start, end). Exclude old calls,
count a repeated cumulative snapshot once and include growth after a reset.
Check wrapped commands and the share of output in replies over 4,000 characters.
Keep transcripts private. One verification call can invoke multiple checks.
