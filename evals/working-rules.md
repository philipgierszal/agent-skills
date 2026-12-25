# Shared working rules: shorter text (2026-12-25)

Change: `agent-instructions/working-rules.md` rewritten to roughly half its length. The up-front checklist of rule 2 is gone,
technical choices are no longer asked, and a few owner-only topics are named in rule 1.

Scenarios to compare before and after. They were not run against a model; this records the intended behaviour, not proof.

| Request | Before | After |
|---|---|---|
| Vague request with several ideas | Checklist, then all questions in one batch | Rows registered, work starts; a question only if readings differ |
| Purely technical choice (a faster test setup) | Could be asked | Recommended route taken and reported |
| Change to money, people, rights, passwords, production or outside messages | Asked | Still asked |
| Owner silent for more than 10 minutes | Question on the task with lettered choices | Same |

The rule numbers 1-10 are unchanged, so existing references to them still point to the same subject.
Checks: `tests/test_agent_instructions.py` (model picks point to one home, no step limit).
