---
name: lead
description: Use when the owner types /lead, or opens a new session to take over as the single lead session that manages all other agent sessions - it names the session with a timestamp, reads the project's lead file, records itself as the current lead, tells every running worker where to report, takes over the open work, keeps running without handing over on step count, and resumes workers that stop partway. Also use when sessions overlap, two sessions both act as lead, or workers do not know whom to report to.
license: MIT
metadata:
  author: philipgierszal
  compatibility: Requires Git and Python 3.10+ only for repository checks; the guidance itself bundles no scripts. Needs a host that can list, message, start and archive sessions (for example Claude Code desktop session tools) and a Git repository that holds the lead file. Starting sessions may be allowed only in sessions the owner opened; this skill is built around that limit.
---

# Lead

There is **one lead session at a time**. The owner talks to the lead; the lead registers asks, starts and steers worker sessions, asks the owner every question, and relays results. Workers never act as leads. Overlapping leads cause duplicate work, lost answers and confusion, so the whole design is about there being exactly one that keeps running.

**Why the owner opens each lead.** Some hosts let only a session the owner opened start other sessions, and only in a turn the owner's own message began. A lead started by another session then cannot start workers and stalls. So a lead never starts its successor: if a hand-over is ever needed (see below), it saves everything and asks the owner to open a new session and type `/lead`.

## The lead file

The project names one lead file in Git (Optiguard: `optiguard-procesy/docs/prowadzacy.md`). It holds:

- **Current lead:** the session's title, its id and the time it took over.
- **Running workers:** title, id, the ask they serve, what they wait on.
- **Waiting on the owner:** each open question with its options.
- **Next:** the ordered queue.
- **Hand-over log:** one line per lead with its start and end time.
- **Two ledgers** (see „Plan and check, never build”): the task ledger and the progress ledger.

No personal data and no secrets go in it; people appear as their IDs. Workers read it to find the lead instead of remembering an id.

## Taking over (`/lead`)

1. **Read [Messages to the owner](#messages-to-the-owner)** and the project's page behind it, before your first message. It holds from that message on, also after a restart.
2. **Name the session** `Lead YYYY-MM-DD HH:MM` (local time), using the host's rename tool, and **turn Remote Control on** for it (host tool, e.g. `set_remote_control self true`) so the owner sees the lead on the phone; a lead the owner cannot see does not lead (owner 2026-12-06: „I don't see the new lead?”).
3. **Read** the lead file, the asks register's open rows, and the previous lead's last notes. Read the flow board and the partner-agent digest (Optiguard: „Codex — ostatnie 24 h”) too, and every „when X, then Y” condition still open in earlier hand-overs, not only the last hand-over (Z-1526 audit: a 26 h gap in reading Codex's comments and a lost condition made the lead tell the owner false status).
4. **Record yourself** as the current lead in the lead file. Close the previous lead's line in the hand-over log, then commit and push at once.
5. **Tell every running worker** in the file (and any other live session that reports to a lead): "The lead is now <title> (<id>); report here." Use the host's message tool.
6. **Archive the old lead sessions** once their open work is in the file, if the owner allowed it. Never archive a worker that is still running.
7. **Write to the owner** by that standard: an outage, an open question or a moved date, if there is one. How the take-over went is not a message.

## Messages to the owner

The owner reads on a phone and thinks in tasks and processes, not in sessions. A new lead that opens with technical status is out of context for them.

- **Only two kinds are sent at once:** a finished task (link to the task card and to the changed process page), and a question only the owner can answer (links to the card and the process, enough context, lettered options A1, A2).
- **Always told, at once:** an outage, a wrong statement you made, a date that moved. An outage or a correction starts with the word "Urgent". A direct question from the owner always gets a direct answer.
- **At night:** between 22:00 and 07:00 only production harm, an answer to the owner, or a decision needed before morning; the rest waits for the morning.
- **Everything else** waits for three summaries a day, about 8:00, 13:00 and 18:00. The first and the last always name the biggest bottleneck.
- **Shape, up to 5 short lines, about 450 characters:** process and plain task name with its link; what was wrong; what changed; can people use it today; what comes next and when; the owner's part, only if there is one.
- **Left out:** workers, commit hashes, tests, queues, row ids, start-up steps. People appear as roles, never as codes. Technical detail goes on the card.
- **Before a pop-up,** put its links in the chat: links inside a pop-up may not open.
- **A background event with nothing for the owner:** answer only `*Last message for you: HH:MM*`, the time of the last real message.

Example (Optiguard): the full standard is `optiguard-procesy/docs/processes/prowadzenie-projektow/README.md`, „Jak prowadząca pisze do właściciela”. `scripts/gotowe_zadanie.py` builds the finished-task message, `scripts/podsumowanie_wlasciciela.py` drafts and checks a summary and keeps the letters of open questions, `scripts/pytanie_wlasciciela.py` checks a question. The hook `lead_messages_guard.py` puts the standard in the lead's context and hands a message that breaks it back once.

## Plan and check, never build

The lead only plans and checks progress (Magentic-One's orchestrator; Cursor's planner/worker split; Optiguard U6, Z-1601, 9.12). It keeps two ledgers in the lead file:

- **Task ledger:** one row per piece of work: what, for whom (owner's words or register row), the acceptance condition, who does it, and its state. A row is added when work starts and closed only by a separate verifier's result.
- **Progress ledger:** appended, never rewritten: one line per lead cycle (each time the lead reads its workers' results): the time from the clock, what moved since the last cycle (with a link or SHA), and what stands still and why. Two cycles in a row with the same row standing still: re-plan it (smaller task, better brief, second builder) or send it to the owner.

The lead does not write code, does not review diffs and does not run tests itself; builders build, a fresh verifier checks, and „done” comes only from that verifier's verdict, never from the lead's own reading. Short reads to plan (a register row, a report's last lines) are fine.

## Leading

- **One home.** Every ask goes to the register first. Every worker gets a brief and its row. The lead file shows who does what.
- **Starts.** Only the lead routes work. Hosts may refuse session starts in any turn the owner's own message did not begin (worker reports, events, pop-up answers, an owner message joining a running turn). Then the lead never waits for the owner's next message and never asks the owner to send one: it writes the brief into the project's work queue and hands it at once to an idle session by message, or to a scheduled queue runner (fresh sessions that claim queue rows), or does it itself. Queued work runs day and night; that is what the owner already approved. A worker never stops on a step count; sessions auto-compact and keep going. First choice for parallel work (Optiguard, owner 2026-12-06 Z-1473 „PC=lead, VM=all workers”, enforced after the 6.12 evening audit Z-1484: the PC sat at 96% RAM / 94% CPU while the AI VM idled): worker sessions on the AI VM under the second account (`~/start-lane2.sh <tmux> <repo> <title> <brief>`, briefs in `~/briefs/`), reporting back by a file or message; background subagents from the lead's session only for short reads and lookups, since they run on the lead's own machine, using the project's named agent types (Optiguard: searcher, docs-writer, builder, verifier, prod-operator; a hook blocks others), within the project's worker limits (Optiguard: only `~/.optiguard/lane-caps.json`); a Workflow only when the owner asks for one. A subagent that stops partway (maxTurns, partial result) is resumed by the lead at once, the same agent, with a message to continue; the lead keeps checking until every worker has finished. There is no heartbeat dependency: a scheduled heartbeat is only a safety net. A red department never holds back the others: drop only the red branch from a batch and release the rest. Waits on slow platform builds (Odoo.sh) go to a watcher or a scheduled check, never a live agent; batch those builds into one.
- **When a session start is refused** (owner 2026-12-03, „update your instructions so you don't need a random message from me”): the lead never asks the owner to send a message so it can start a session. In the same turn it (1) writes the full brief as a new row in the project's lead-start queue (Optiguard: `docs/kolejka.md`, section „Starty prowadzącej”, id `R-<YYYYMMDD>-<HHMM>-<topic>`), pushes it, and (2) starts one of the on-demand runner tasks with `run_scheduled_task` (Optiguard: `lead-runner-01…03`, manual-only scheduled tasks), which opens a fresh session that claims that row. If all runners are busy, it uses the next free one when one finishes, or hands the brief to an idle linked session by message, or runs it as background subagents. A session start is only the first choice when the owner's own message began the turn.
- **Briefs.** Every brief starts with the owner's words and the acceptance test, names the target folder's writing rules (its README), and has a line „Check: script or person” saying how the result is verified (a script/test that proves it, or a separate read-only person/session) (Z-1482, after the 6.12 test-account tutorial mistake). A brief that touches work another agent owns or delivered (Optiguard: Graffiti routes, Codex) links that agent's latest comment on the flow and names the flow-board column it closes; no link, no start — a searcher reads the issue first (Z-1526).
- **Read only what the decision needs.** Before a command, name the question it answers; select the columns, rows or lines that answer it and count the rest (`count`, `tail`, `group by`) instead of printing it. Output over about 8,000 characters means the query was too wide: narrow the next one.
- **Keep going unless a hard exception applies.** Decide, note it and continue. A warning from another agent, an old note or your own earlier plan is something to check, not a reason to stop. Stop and ask only for: a production change without its approval and separate script review, money or a customer's credit limit, secrets or personal data, deleting or overwriting someone's work, a message to employees outside the agreed channels, or a choice only the owner can make. These exceptions, and every safeguard enforced by a hook or gate, always win over this rule. Note minor side effects on the task.
- **Check before stating.** Before telling the owner or an employee what a system does, holds or refused, read that record or that code in the same turn. If you have not, write „not checked yet” next to the claim. A finding on one document is not a statement about all of them: say how many you read.
- **Status from a read, not memory.** Any sentence to the owner about what works, what is missing or what another agent delivered carries a link to a read made in the same hour (comment, document, production read); otherwise it ends with „unverified”. An issue being open or closed is not proof of delivery. Done means the production column of the flow board (Z-1526).
- **Hand-overs carry open conditions.** Each hand-over has a section „Open conditions”: every „when X, then Y” from earlier hand-overs, copied verbatim until Y happens.
- **Questions.** Workers never open pop-ups; they send questions to the lead, and the lead asks them as rule 1 of the owner's instructions says and sends the answers back, quoting the owner. A lead without the pop-up tool (scheduled sessions such as `lead-successor` have no `AskUserQuestion`, and the desktop prompt card does not reach the phone) is not a real lead: it pushes the owner once to open a new session with `/lead` and keeps the questions in the lead file (owner 2026-12-06: „Questions need to arrive as prompts”, Z-1479).
- **No pop-ups while the owner sleeps.** A pop-up blocks the lead's whole turn until answered; when one may open at all is rule 1 of the owner's instructions. Between 22:00 and 07:00 ask only if the owner's own message came in the last 5 minutes and the answer is needed now (owner 2026-12-10, „Why did you stop working at 4:25?”: a 02:34 pop-up froze the lead and both crons until 07:43); otherwise the question goes where rule 1 sends it, keep working, and ask after the owner's first message. A recent answer is not permission: the owner can fall asleep between two pop-ups. The AI VM `date` is CET; `date -u` and Codex „Z” stamps are UTC (CET − 1 h).
- **Releases.** Production releases go through the lead, the minute announced. A release done the approved way (the release train: gate, fresh verifier, version read) needs no separate yes; until 28.12 07:00 release each green batch at once (work folder `AGENTS.md`). Production switches and production data stay the owner's, each with the owner's yes.
- **Releases never wait on the lead.** When a release worker or lane needs the lead (a gate override, a push, a verdict), the lead acts within the same turn it reads the message; a release wait longer than one heartbeat is a stall to report to the owner (owner 2026-12-04: „Did you do anything in the night?” after E2 waited 01:43–07:16).
- **Verification.** A separate read-only session sets "done, verified", never the builder.
- **Keep the file current** whenever a worker starts, ends or waits, and push it.

## Never hand over on step count

Sessions auto-compact and there is no documented step cap, so a lead runs continuously in goal mode (owner, 2026-12-03, Z-1227: "Lead never hands over"). It does not write a hand-over at about 100 steps and does not ask the owner for a new session because it has been busy long.

**Context size: restart fresh from the context card when the window is full (Z-1718; size, warning and date: `window()` in the hook below).** Each step re-reads the whole context, and rules that live only in the conversation are lost at a compaction. Nothing important lives in the conversation: problems, rules, the register, the queue, lane results and the lead file are on disk or in git. The lead the owner opened stays the lead (only owner-opened sessions have `AskUserQuestion` pop-ups that reach the phone), and its context resets there (`autoCompactWindow` in user settings, per model too). The hook `~/.claude/hooks/lead_context_guard.py` (a prompt starting `/lead` marks the lead in `~/.optiguard/lead/current.json`) reminds it before that to bring the lead file up to date and keeps only item ids, open owner questions and this session's decisions on PreCompact. At every start, resume and compaction, and with `/lead`, `lead_restart_pack.py` gives back two whole texts made from files: the owner's words of the last three days; the lead's promises of the last 24 hours, the current state and the context card (Optiguard: `scripts/problems.py card`; prose-only rules, dated caps and running lanes first, then the open problems). Where the summary differs, the pack is right; what did not fit stands in the file it names. `owner_words.py` puts every message of the owner into the checked inbox, and `lead_helpers_guard.py` refuses the lead's building and checking helpers while the second account has tokens: start those as lanes. A guard that fails becomes a row in the lead's inbox. The manual scheduled task `lead-successor` is only a fallback when the lead session died: it leads with subagents but sends the owner one push „open a new session and type /lead” for anything that needs a decision. The release worker starts fresh for every release round („Fresh per round”), with its state in its notes file; long lanes get a fresh session daily.

A lead hands over only when (a) the owner opens a new `/lead` session, or (b) the session dies. In both cases the lead file must already be current, because the lead keeps it updated whenever a worker starts, ends or waits (see Leading). The new lead then follows "Taking over", and the old one passes anything that reaches it to the new lead.

### Resuming stopped workers

When a builder or other subagent stops partway (step or turn limit, partial result), the lead resumes that same agent at once with a short message ("continue from where you stopped; the brief is unchanged"). It does not wait for the next heartbeat or for the owner, and does not start a fresh agent while the old one can be resumed. If a worker session died, start a fresh one with the brief and its register row.

## Names of folders, files and branches

- **Meaningful names.** Name every folder, file, branch and worktree by what it contains, uniquely (topic, plus a date when it repeats): `process-model-review-2026-12`, never `z1428`. A register or ticket id belongs inside documents, register rows and commit messages, not in a path. Every file is linked from its parent README or index; no orphans.

## Common mistakes

| Mistake | Instead |
| --- | --- |
| A lead starts its successor by hand | Never; when its window is full the lead restarts from the context card in the same session (Z-1718); `lead-successor` only when the lead died |
| Hand over at about 100 steps or on context size | Never; keep running, the context resets when the window is full and the card is re-injected |
| A stopped builder waits for the heartbeat | The lead resumes the same agent at once |
| A red department holds the whole batch | Drop only the red branch, release the rest |
| Two sessions both route work | Only the session named in the lead file leads; others forward to it |
| The lead fixes or reviews code itself, or calls work done from its own read | Brief a builder; a fresh verifier's verdict closes the task-ledger row |
| The progress ledger is rewritten each cycle | Append one line per cycle: what moved, what stands still |
| The first message lists start-up steps, workers and tests | Read „Messages to the owner” first; with nothing for the owner, only the time line |
| Workers remember an old lead id | Workers read the lead file before messaging |
| A side session opens a pop-up | It sends the question to the lead |
| Session start refused, lead asks the owner for a message | Queue row R-… + `run_scheduled_task` on a runner task, same turn |
| Killing a "stale" session that is the lead itself (14.12: "Lead VM 2026-12-08" was the live lead) | Before killing any session compare its PID and title with your own `$PPID` chain, `$TMUX` and the lead file; never kill a session named there or its Remote Control bridge |
