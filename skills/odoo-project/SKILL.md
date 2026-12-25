---
name: odoo-project
description: Use when an agent reads or changes projects, tasks, milestones, dependencies, timesheets or project status updates in Odoo Project (Odoo 17-20) - creating or updating tasks, logging time, posting the weekly status, checking a project's health, starting a project from a template - through the bundled governed script that checks a policy before every write, reads every write back, keeps an audit log, never deletes and never sends e-mail. The tracker adapter for the project-management skill.
license: MIT
metadata:
  author: philipgierszal
  compatibility: Requires Git and Python 3.10+ (standard library only) for scripts/odoo_project.py; tested against Odoo 20 Enterprise on Odoo.sh over JSON-RPC (/web/session/authenticate, /web/dataset/call_kw). Credentials come from a local KeePassXC adapter (keepassxc-agent-secrets) or, for a sandbox, environment variables.
---

# Odoo Project

Drive Odoo Project with `scripts/odoo_project.py`. Follow the `project-management` skill for *what* to do; this skill is *how* to do it in Odoo. Use the script for every tracker read and write instead of ad-hoc RPC, so the policy, the read-back and the audit log always apply.

## Setup (once per organisation)

1. A configuration file without secrets ([configuration](references/configuration.md)): environments (URL, database or a pattern to find it, the agent login expected), the credential provider (KeePassXC adapter service and entry UUID), policy overrides, WIP and cadence limits, backlog stage names, audit log path. Default location `.agents/odoo-project.json` in the repository the agent works from, or `$ODOO_PROJECT_CONFIG`.
2. The agents' own Odoo login, its password in KeePassXC (see `keepassxc-agent-secrets`). Never a person's login.
3. In Odoo: Project settings with milestones, task dependencies and project stages on; one project template per project kind ([Odoo mapping](references/odoo-mapping.md)).

## Commands

```text
python scripts/odoo_project.py [--config C] [--env E] [--owner-approved "<owner's words>"] <command> ...
  whoami                                   environment, Odoo user id and login of the session
  projects [--all]                         active projects with stage, manager, last status
  project --project P                      one project: settings, stages, milestones, last 3 status updates
  tasks [--project P] [--assignee U] [--stage S] [--open] [--search T] [--limit N]
  task --task T [--messages N]             one task with dependencies, sub-tasks and recent chatter
  health --project P                       framework checks and the rule-based suggested status
  create-task --project P --name N [--assignee U ...] [--deadline D] [--milestone M] [--parent T]
              [--depends-on T ...] [--tag G ...] [--stage S] [--priority 0|1] [--description TEXT]
              [--asked-at TIME] [--work-started TIME]
  update-task --task T [same fields] [--state 01_in_progress|02_changes_requested|03_approved|04_waiting_normal|1_done|1_canceled]
  comment --task T --body TEXT             internal note (never an e-mail); simple HTML becomes formatting;
                                           prints COMMENT_SAVED <id> <text read back>, exit 1 when it is not found
  log-time --task T --hours H --body TEXT [--date D] [--employee E]
  milestone [--milestone M] --project P --name N --deadline D
  status --project P --name N --status on_track|at_risk|off_track|on_hold|done --progress PCT --body TEXT
  project-settings --project P [--milestones on|off] [--dependencies on|off] [--description TEXT] [--name N]
                                           owner's yes required by default
  members --project P [--add U ...] [--remove U ...]   project followers; owner's yes by default
  archive (--task T | --project P)         archive, never delete; a project needs the owner's yes by default
  create-project --name N [--template P]   owner's yes required by default
```

Output is UTF-8 JSON on stdout on any console; every failure (refusal, Odoo error, network, missing credential) is `{"error": ...}` on stderr with exit code 2. Refusals and failed writes are audited too. `projects` marks the configured `template_projects`; `health` skips them.

## Policy (built in; the configuration may tighten or, per environment, loosen it)

| Action | Default | Meaning |
| --- | --- | --- |
| task create / update / comment, time log, milestone create / update, project status | `auto` | written, read back, audited |
| task archive | `auto` | written, read back, audited |
| project create, project settings, member change, project archive | `owner` | refused unless `--owner-approved` quotes the owner's words, which go into the audit log |
| delete (any record) | `deny` | always refused; cancel a task (`--state 1_canceled`) or archive instead |

A sandbox environment (for example a staging copy) may set `"policy": {"project_create": "auto"}` in its environment block. Delete stays denied everywhere.

A test run (unittest, pytest, a `*_cases.py`, `*_test.py` or `test_*.py` program, and the scripts it starts) is refused every address except this machine, so a test without a fake connection cannot write to a real Odoo.

Every write runs with Odoo context that suppresses assignment notices and auto-subscription, and comments are internal notes, so **agent writes send no e-mail**. After a write the script reads the record back and fails loudly if a field differs.

Descriptions, comments and status texts take plain text (line breaks stay) or simple HTML without attributes: `p br ul ol li pre h3 h4 table thead tbody tr th td b strong i em u code` and `<a href>`. Scripts, tags with attributes, unclosed tags and links that are not allowed (`link_prefixes` for descriptions, `http(s)` for comments) are shown as text. Any other HTML tag (`div`, `span`, `h1`, …) is refused with exit code 2 before the write.

## Working rules

- Read live names and IDs (`project`, `tasks`) before writing; never hard-code stage or tag IDs from documentation, which drifts from the live system.
- Give `create-task` the time of the person's message as `--asked-at`, and `--work-started` when work began before the task existed; both go into an internal note and the audit log (`asked_at`, `work_started_at`, `made_after_start`), so the time from request to result can be measured without guessing.
- Put the acceptance criterion in the task description and the evidence in a comment before setting `1_done`.
- A dependency is `--depends-on`, not a sentence: Odoo then shows the task as waiting until its predecessors are done.
- Use `health` at session start and before each weekly `status`; take its suggested status unless you have a stated reason to report worse.
- Name the owning agent session in the task (description or a comment) when agents share one login.
- Production writes follow the organisation's approval rules; this script enforces the policy above, not those rules.

## Verification

`python -m unittest tests.test_odoo_project` (offline rules) and, on a test environment, a walk of every command that also counts `mail.mail` rows before and after (expected: no new mail). Record the walk in `evals/odoo-project.md`.
