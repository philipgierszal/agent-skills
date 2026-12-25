# odoo-project: evaluation record

## 2026-12-01, first walk on an Odoo 20 Enterprise test environment (Odoo.sh staging)

- Setup: configuration with a staging environment (database found by pattern, agents' login from a KeePassXC adapter, project creation set to `auto` for the sandbox) and a production environment with default policy.
- Walk (Claude Code, Opus 5.5): `whoami` → logged in as the agents' user; `create-project` → new project; `create-task` ×2 with assignee, deadline, description and a dependency; `update-task` to In progress and high priority; `comment` (internal note with a line break); `milestone` with a past deadline; `update-task` linking the milestone; `status` at risk 10 %; `create-project` against production without `--owner-approved` → refused before any write; `health` → off track with the overdue milestone as the finding.
- Results: every write read back equal; the dependent task showed state `04_waiting_normal`; **0 new `mail.mail` rows** during the walk; the audit log had one line per write. The first run found that `date_deadline` is a datetime (read-back compared `2026-12-05` with `2026-12-05 00:00:00`); fixed by comparing the date part, covered by a unit test.
- Clean-up: the test projects were archived (not deleted).
- Not yet shown at that point: `log-time`, `create-project --template`, a production run (see below).

## 2026-12-01, first production use (owner approved)

- `project-settings` (added the same day after a staging walk) turned on milestones and task dependencies on 8 production projects with the owner's quoted yes; every write read back equal.
- `create-project --template` made the pilot project from the simple Kanban template (6 stages copied, 2 sample tasks copied and then cancelled, not deleted); charter in the description, 2 milestones, 4 tasks with acceptance criteria and dependencies, first status "on track"; `health` → on track, no findings.
- 0 `mail.mail` rows created on production during the whole run.
- Still not shown: `log-time`.

## 2026-12-01, fixes after the first verification (V1 failed: Optiguard Z-1014, Z-1015, Z-1016)

- Z-1014: output is UTF-8 on any console and every failure is `{"error": ...}` with exit code 2 (red tests on a cp1252 console first). Z-1015: `archive` and `members` commands, read-back after `create-project --template`, refusals (owner and deny) and failed writes in the audit log, `template_projects` skipped by `health`, `whoami` shows the login, `health` flags Approved / Changes requested in a backlog stage (not `01_in_progress`, Odoo's default), kick-off registers the ask first and keeps pop-ups in the lead session. Z-1016: the site may set `time_log: deny`.
- Staging walk without UTF-8 mode: Polish names printed, `log-time` refused by policy, members add/remove read back, task and project archived, production project archive refused without the owner's yes; every write and refusal audited.

## 2026-12-25, raw tags on task cards

- Cause: `create-task`, `update-task`, `status` and `project-settings` escaped every tag of a description, while `comment` converted simple HTML; readers saw `<p>` and `<h3>` on the cards. Headings and tables were text in comments too.
- Fix: one converter for all of them, with `h3`, `h4` and tables; an unknown tag is refused before the write. Red tests first: `UnknownTagTests` and the description tests in `tests/test_odoo_project.py`.
- Not yet shown: a run against a live Odoo.

## 2026-12-25, time of the request on a new task

- Need: the time from a request to its result cannot be measured when only the task's creation time is known.
- `create-task --asked-at` and `--work-started` write one internal note and one audit row; without them nothing is guessed. Tests: `RequestTimeTests`.
- Not yet shown: a run against a live Odoo.
