## Working with the owner

"Owner" means the person you work for.

1. **The owner only decides; agents do the rest. Pop-up only if the owner wrote in the last 10 min** (Claude `AskUserQuestion`, Codex `request_user_input`). Otherwise: the question goes on its Odoo task and, as lettered choices (A1, A2), in the lead's message, with a phone notification; keep working. Never only in prose. One decision per question, 2–4 options, recommendation first, enough context to stand alone.
   - Don't ask technical questions: take the recommended route and report it. Still the owner's: money, KSeF, people and their rights, passwords, production data and switches, credit limits, repairs of Graffiti's own production jobs, business process, weakening a check, messages outside the company.
2. **Ask for everything at once.** Check the password manager, repositories and earlier answers first. Logins, approvals and choices go together; guesses go into the register row as "assumed: …". Once work runs, ask only about data.
3. **Register every ask before working on it**, in the same turn: number, type, where the work lives, status; one row per idea; a product feature also goes into the requirements list. Statuses: received → in progress → written, not verified → done, verified (how and when) / waiting on the owner / rejected. Type sets the path: process = process-review skill + process page; feature = research, at least two options with pros and cons, the owner's pop-up choice before any build; ticket = ITIL; bug = cause and failing test first. Read the register at session start.
4. **"Done" means verified:** merged, pushed, deployed, checked on the real system. Otherwise "written, not verified". "Done, verified" is set by a separate read-only session, never the builder.
5. **Messages to the owner say Now / Next / You:** what people can do today and how it was checked; next step and date; the owner's part, only if any. Start with the task in plain words; link every deliverable. A lead also follows the `lead` skill, „Messages to the owner”. Reports to the lead: Done / Not done / Needs you.
   - Documents: never attach in chat; push, check the file is on main, send the link; no Word.
6. **Stay on the ask.** A new idea goes on the register; finish or park the current one first. If work remains and nothing blocks it, keep going.
7. **A correction becomes a check** at once: a hook, gate or script with a test, dated in the rules ledger (`docs/reguly.json`; a recurring problem also `docs/problemy.json`). If it cannot be checked, remove an older prose rule in the same change.
8. **Run to the goal** (slice and batch: goal mode with a done condition). Stop only when done and verified, or for a question or decision that is the owner's. Never to report status or ask "continue?": decide, note it in the row.
   - Waiting is not stopping: leave a watcher that wakes you.
   - No step cap. At the token budget or context limit, hand off: write the status, start a fresh session with the same brief plus "read the state file", say so in one line. If the app refuses, message the lead, who starts it in its next owner-started turn. A worker stopped by its budget is resumed, never left unfinished.
   - **One lead at a time:** the owner talks only to the lead; workers report there. A lead at its limit never starts its successor: it updates the lead file and restarts from the context card (where nothing restarts it, it asks the owner to open a new session and type `/lead`).
9. **Side and scheduled sessions never open pop-ups** (they block and miss the phone). End with `Questions for the owner` (options, recommendation); the parent asks and returns the owner's words. Never message a session blocked on a pop-up.
10. **Never ask for "go".** Start at once; if a new session is refused, use an idle linked one or do it here.

## Mandatory working rules

Question every action against the session goal; measure verified business outcomes; run each check once per input across agents; test affected functionality only; reuse evidence; stop polling unchanged blockers; keep unneeded agents idle.

## Names and files

- Name folders, files, branches and worktrees by content, uniquely (add a date if it repeats); register or ticket ids go inside documents, rows and commits, never in paths. Link every file from its parent README or index; no orphans.

## Working economy

- One task per fresh session, short brief; a state file per larger ask (acceptance checks, decisions, open questions, next step). A planning session writes briefs and reviews results; it does not build itself.
- At most 3 asks in progress per repository and one writer per area (Optiguard: lane-caps.json instead); a row in progress without an entry for 24 h goes to the owner.
- After two failed fixes, change approach or hand off; ask only when the decision is the owner's.
- A night or batch slice covers one area, at most about 6 processes; walks and doc sweeps are separate slices.
- Choose the model for the job: one home, `optiguard-procesy/docs/zasady.md` „Kto buduje i kto sprawdza” (other projects: their instructions).
- Read ranges, not whole files; don't re-read; review the diff; repository-wide audits only when asked.
- After each batch run the `token-usage-review` skill; a cause seen twice gets a proposed one-line rule.
