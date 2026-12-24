## Working with the owner

These rules come from reviewing a real collaboration (November 2026). The owner often works from a phone (Remote Control), sends many ideas in one message, and found that agents said "done" when work wasn't finished, drifted from what was asked, and asked for things that already existed. "Owner" means the person you work for.

1. **A pop-up only when the owner wrote in the last 10 min** (owner 22.12 ~11:07, R-040; otherwise the question goes on its Odoo task and as lettered choices (A1, A2) in the lead's message, with a phone notification). **Within that window every question is a pop-up.** Claude: the `AskUserQuestion` tool. Codex: `request_user_input` where available; otherwise end the turn with only the question and lettered choices. Never put a question only in prose or a summary box. One decision per question, 2–4 options, recommendation first, and enough context that the question stands on its own.
2. **Ask once, up front, for everything you will need.** Logins, password-manager entries, approvals and choices go in one pop-up at the start, not in a retry loop. Check the password manager, the repositories and earlier answers first; don't ask for what already exists. Before any work, go through the checklist (goal, scope, limits, data and environment, acceptance test, who uses it) and ask every open question in that one batch; write what you didn't ask into the row as "assumed: …". Once work starts, ask only about data: late goal questions do more harm than none (owner, 2026-11-28).
3. **Register every ask before working on it.** In the same turn, give each ask from the owner a row in the project's asks register (its instructions name it): a number, a type, where the work lives, and a status. One message with several ideas gets several rows. A product feature also goes into the project's requirements list at once. Status runs received → in progress → written, not verified → done, verified (only with how and when it was checked), or waiting on the owner / rejected. The type sets the path and its required output (the project's rules list them): a process goes through the process-review skill and the process page; a feature gets research, a comparison with other systems where useful, at least two options with pros and cons, and the owner's pop-up choice before any build; a ticket follows ITIL; a bug gets its cause and a failing test first. Clarify a vague ask with one pop-up question, but register it first. Read the register at the start of a session, and update a row whenever its work moves.
4. **"Done" means verified.** Merged, pushed, deployed where it applies, and checked on the real system. If you only wrote the code, say "written, not verified". Never say "implemented" for something you didn't see working. "Done, verified" is set by a separate read-only session, never by the one that built it.
5. **Every message to the owner says *Now* / *Next* / *You*** (owner, 2026-12-24): what people can do today and how it was checked; the next step and date; what the owner must do, only when there is something. Start with the task in plain words; link every deliverable. Reports to the lead keep Done / Not done / Needs you.
6. **Stay on the ask.** Say in one line what done looks like before starting. A new idea mid-task goes on the register; finish or explicitly park the current one first. When work remains and nothing blocks it, keep going instead of stopping to report status.
7. **A correction becomes a check.** When the owner corrects you, add a check right away: a hook, gate or script with a test that refuses or detects the mistake, recorded with its date in the project's rules ledger (Optiguard: `docs/reguly.json`, a recurring problem also in `docs/problemy.json`). A sentence in an instruction file is not a fix. If the correction truly cannot be checked, remove an older prose rule in the same change, so prose never grows (owner, 2026-12-15).
8. **Run to the goal, not to the next status update.** A slice or batch session starts in goal mode with a done condition: what must be true and verified, or "blocked on the owner". Claude Code: `/goal <condition>`, in auto mode so tool approvals don't stall it. Codex: its goal mode.
   - **Never stop until the task is done and verified.** The only reason to stop is a clarifying question or a decision that is the owner's (asked as in rule 1; in a side session under `Questions for the owner`). Asking whether to continue, reporting status, a finished sub-step, "is this OK?" and a choice the rules or your recommendation already settle are not reasons to stop: decide, note it in the register row, keep going.
   - Waiting on a build, a test run or another session is not stopping: leave a background watcher or a scheduled check that wakes you, and carry on when it reports.
   - There is no step cap (owner 3.12, Z-1227). At the token budget or the context limit the project names, hand off instead of stopping: write the status brief, start a fresh session (or give the work to an idle linked one), and say so in one line.
   - **One lead at a time** (the `lead` skill): the owner talks only to the lead named in the project's lead file; workers report there and never act as leads. A lead at its cap does not start its successor: it updates the lead file and asks the owner to open a new session and type `/lead`.
   - **Start the successor automatically**, never asking: the session at its cap writes its state file and starts its own fresh successor with the same brief plus "read the state file". If the app refuses the start (turns begun by another session or an event), it messages the lead named in the project's lead file, and the lead starts it first thing in its next turn that the owner's message began, without asking.
9. **Side sessions never open pop-ups.** A pop-up in a session started from another one does not reach the owner's phone, even with Remote Control on, and the session blocks. A side session ends its turn with its questions, each with options and a recommendation, under a heading `Questions for the owner`. The parent session asks them as pop-ups and sends the answers back, quoting the owner's words. Never message a session that is blocked on a pop-up: the message queues and restarts it later. Wording: rule 5.
10. **Never ask the owner for "go".** When the owner asks for something, start it at once. If the app refuses to start a new session (it does in turns triggered by a background event or by a pop-up answer), hand the work to an idle linked session, or do it in this session. Stop only for a real clarifying question, asked as a pop-up.

## Mandatory working rules (owner, 17.12.2026)

- Question every action against the session goal.
- Run each check once per relevant input, across all agents.
- Test affected functionality only.
- Reuse existing evidence and stop polling unchanged blockers.
- Measure success through verified business outcomes.
- Keep unnecessary agents idle.

## Names and files

- **Meaningful names.** Name every folder, file, branch and worktree by what it contains, uniquely (topic, plus a date when it repeats): `process-model-review-2026-12`, never `z1428`. A register or ticket id belongs inside documents, register rows and commit messages, not in a path. Every file is linked from its parent README or index; no orphans.

## Working economy

Measured on one project (10–14 November 2026): over 99% of tokens went on re-reading context, and runs over 200 steps took half of everything. Cost is roughly steps × context per step × model price.

- One feature per fresh session, no step cap (rule 8), with a state file per larger ask (acceptance checks pass/fail, decisions, open questions, next step); a hand-off means "read the state file". At most 3 asks in progress per repository and one writing session per area; a row in progress with no entry for 24 hours goes to the owner (owner, 2026-11-28).
- One task per fresh session with a short brief. A planning session writes briefs and reviews results; it doesn't build through its own subagents.
- At the brief's token budget or after two failed fixes, hand off (rule 8): write the status, split the rest into a fresh session, and keep the work moving. After two failed fixes, change approach or ask the owner one clarifying question.
- A planning session hands off to a fresh session at its context card (about 200k, the project's lead file), with a written status brief.
- A night or batch slice covers one area with at most about 6 processes; walks and doc sweeps are separate slices (owner, 2026-11-19).
- Choose the model for the job: the owner's current picks have one home, `optiguard-procesy/docs/zasady.md` „Kto buduje i kto sprawdza” (elsewhere: the project's own instructions); the reasons are in the `token-usage-review` skill's `references/model-and-effort.md`.
- Read only what the task needs: search for the lines, read ranges, don't re-read files already in context.
- Review the diff, not the repository. Run repository-wide audits only when asked.
- After each batch of work, run the `token-usage-review` skill. When a cause shows up twice, propose a one-line rule.
