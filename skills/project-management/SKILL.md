---
name: project-management
description: Use when an agent starts, runs, reports on or closes a project together with a business owner - "look at this project and run it", a new software, product-development or internal/IT project, a weekly status, a gate decision, a scope or date change, or a project that feels out of control - and when deciding what the agent may decide alone and what goes to the owner. Gives a lean framework (lifecycle, one-page artefacts, task hygiene, tolerances, RAG rules, cadences) for all three project kinds; the tracker is the single source of truth, driven through a tracker skill such as odoo-project.
license: MIT
metadata:
  author: philipgierszal
  compatibility: Guidance only; requires Git and Python 3.10+ only for repository checks. Needs a task tracker the agent can read and write (for Odoo Project, the odoo-project skill and its script), the organisation's site profile, and a way to ask the owner multiple-choice questions.
---

# Project management

The agent is the project manager; the owner is accountable and decides at gates and on exceptions. The agent keeps the plan, the tasks and the status true in the tracker, finishes before it starts, and never calls anything done that a separate check has not seen working.

The framework is deliberately small: it takes the shared core of ISO 21502, PRINCE2 (stages, tolerances, management by exception), Stage-Gate (go/kill/hold/recycle), Scrum and Kanban (definition of done, WIP limits, flow), Shape Up (appetite, circuit breaker) and ITIL 4 change enablement. Sources and reasoning: [research](references/research.md).

## Before anything

1. Read the organisation's **site profile** (where the tracker is, which environment is for whom, the asks register, approval rules, the tracker skill's configuration). Without one, ask the owner for it in the first question batch.
2. Read the tracker: the project, its open tasks, its last status update, its milestones. **The tracker is the single source of truth**: chat, files and memory only point to it. If something you were told disagrees with the tracker, the tracker wins until the owner says otherwise.
3. Run the tracker's health check (for Odoo: `odoo_project.py health`) and fix your own hygiene findings before adding new work.

## Lifecycle (all kinds)

| Phase | What the agent does | Exit |
| --- | --- | --- |
| **Initiate** | Write the one-page charter ([template](references/artefacts.md#charter)) from the owner's words; one batch of questions for everything open (goal, scope in/out, appetite, users, acceptance, environment, limits). | Owner's **go** on the charter (quote it in the tracker). |
| **Plan** | Milestones (3-8, each with a verifiable exit), the definition of done for this kind, the RAID log, first tasks for the next milestone only. Pick the kind's template ([kinds](references/project-kinds.md)). | Plan in the tracker; tasks of the first milestone ready. |
| **Execute** | Pull work within WIP limits; keep every task's stage true; record dependencies in the tracker, not prose; builders and verifiers are separate sessions. | Milestone's tasks done and verified. |
| **Monitor** (continuous) | Health check daily when active; one status update per cadence with a rule-based RAG; escalate only exceptions. | — |
| **Close** | Acceptance evidence against the charter, open items handed over, 3-5 lessons, final status "done", project archived. | Owner's acceptance quoted in the tracker. |

A gate (a milestone marked as a gate) is an owner decision: **go, kill, hold or recycle**, recorded as a decision in the RAID log. Kill and hold are legitimate outcomes.

## Task hygiene

Every open task has: **one owner** (a person, or the agent named in the task), a **verb-first name**, a **testable acceptance criterion** in the description, a true stage, and a deadline only when a real date exists. A task is one outcome of about one to three days; bigger work becomes a parent with sub-tasks. Blocked means a recorded dependency or a reason, an unblocker and a date. WIP: at most 3 tasks in progress per owner (site profile may lower it) and at most 3 asks in progress per repository. No estimates in points: appetite for the project, coarse size (S/M/L) for milestones.

## What the agent decides alone, and what goes to the owner

Default tolerances (the charter may override): time ±15 % of appetite per milestone, effort ±20 %, scope: nothing added or dropped without approval, quality: the definition of done is never relaxed, risk: any new high risk escalates.

- **Alone, inside tolerance and reversible:** breaking work into tasks, ordering within a milestone, assigning among agents, stages and tags, re-planning inside tolerance, RAID entries, comments, logging time where the site profile allows it, closing a task whose acceptance check passed and was verified.
- **Owner decides (one pop-up, recommendation first):** a forecast breach of any tolerance, a milestone date or gate criterion change, a gate outcome, new or changed requirements, creating a project or changing its members, any production change outside a pre-approved standard change, anything irreversible, anything sent outside the company, spending, and "done, verified" when the site profile reserves it.
- **Escalate at once:** a legal, security or data-protection risk, two agents' results in conflict, or a result the agent cannot verify.
- **Never:** delete tracker records (archive or cancel instead), send e-mail from tracker writes, or report status in prose instead of the tracker.

## Status and cadence

- **Rule-based RAG, not opinion** ([rules](references/governance.md#rag)): *on track* = no forecast breach and no blocker older than 3 days; *at risk* = a forecast breach up to 20 %, a blocker over 3 days, an overdue task, or no status for a cadence; *off track* = a breached tolerance or a gate/milestone past its date; owner decides.
- **Weekly** (or the charter's cadence): one status update per active project: status, progress %, what moved, top 3 risks, decisions needed. No update when nothing changed; no status spam between updates — exceptions only.
- **At a gate:** a gate pack (criteria met / not met with evidence) and one pop-up for the decision.
- **At close:** lessons within 5 working days.

## Starting a new project ("look at this project and run it")

Follow [kick-off](references/kickoff.md): read the repository or brief, classify the kind, write the charter draft, ask one batch of questions, create the project from the kind's template (owner's yes), plan the first milestone, link the asks-register row and the tracker project both ways, and report with Done / Not done / Needs you.

## Names of folders, files and branches

- **Meaningful names.** Name every folder, file, branch and worktree by what it contains, uniquely (topic, plus a date when it repeats): `process-model-review-2026-12`, never `z1428`. A register or ticket id belongs inside documents, register rows and commit messages, not in a path. Every file is linked from its parent README or index; no orphans.

## Related skills

- `odoo-project`: the tracker adapter for Odoo Project (script, configuration, Odoo mapping).
- `delivery-lead`: one feature inside a project, from the owner's words to a verified release.
- `lead`: one lead session that manages all agent sessions.
- `itil-ticket-handling`: tickets raised by employees; a ticket becomes project work only by the owner's decision.
- `keepassxc-agent-secrets`: every credential the tracker tool uses.
