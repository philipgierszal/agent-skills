# Governance: tolerances, RAG, cadence, many asks

## Management by exception

The owner sets tolerances on the charter; the agent works inside them and raises only a **forecast** breach — before it happens, with options and a recommendation, as one multiple-choice question. Defaults: time ±15 % of appetite per milestone, effort ±20 %, scope none without approval, quality never relaxed, risk any new high risk.

<a id="rag"></a>
## RAG rules

Status comes from rules, so two agents reading the same tracker report the same colour.

| Status | When |
| --- | --- |
| On track | No tolerance forecast to be breached; no blocker older than 3 days; no task past its deadline; a status update within the cadence. |
| At risk | A forecast breach up to 20 %; a blocker older than 3 days; a task past its deadline; an acceptance check not yet run at a milestone date; no status update within the cadence. |
| Off track | A tolerance breached; a milestone or gate past its date; a decision overdue. Needs the owner's decision. |
| On hold | The owner paused the project (quote it). |
| Done | Closure accepted by the owner. |

The tracker tool's health check (`odoo_project.py health`) computes the suggested status from these rules; the agent may only make it worse with a stated reason, never better.

## Cadence

- **Session start:** read the tracker and run the health check; no post unless something changed.
- **Weekly:** one status update per active project (template in [artefacts](artefacts.md#status-update)).
- **Gate:** gate pack and one pop-up.
- **Close:** lessons within 5 working days.
- **Exceptions:** immediately, one message, with a recommendation.

## Many parallel asks

Register every ask on intake (asks register row and, if it belongs to a project, a task). Finish before starting: WIP limits per owner and per repository; rank by what blocks users first, then data, then convenience; park the rest visibly in the backlog stage. A new idea mid-task becomes a task or register row, and the current task continues.

## Audit trail

Every stage change, decision and approval is visible in the tracker's history with who, when and why; owner approvals quote the owner's words. The tracker tool also writes a local append-only log of its writes with read-back results.

## Accountability with shared agent logins

When agents share one tracker login, the task's description or a comment names the session that owns it, and the asks-register row names it too. The owner is accountable for every project; an agent is responsible for the tasks it holds.
