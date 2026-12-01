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
