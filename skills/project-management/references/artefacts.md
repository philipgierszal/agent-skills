# One-page artefacts

Each artefact is one page and lives in one place: the tracker project (its description or a linked knowledge article). Never keep a second copy in chat, a file or memory.

<a id="charter"></a>
## Charter

```markdown
# <Project name>  ·  kind: software | product | internal/IT
Owner (accountable): <role or ID>   ·   Agent (project manager): <session or agent name>
Asks-register row: <link>   ·   Tracker project: <link>

## Why
<the problem and the benefit, in the owner's words where possible>

## Scope
In: <bullets>
Out: <bullets>

## Appetite
<time budget, e.g. 6 weeks; effort budget if any>. Circuit breaker: unfinished work is not extended without the owner's decision.

## Acceptance
<testable statements: who does what on which system and sees what>

## Milestones
| # | Milestone | Exit condition | Date | Gate? |

## Tolerances
Time ±15 %, effort ±20 %, scope: none without approval, quality: DoD fixed, risk: new high risk escalates. <overrides>

## Users and stakeholders
| Who | Responsible | Accountable | Consulted | Informed |

## Owner's go
<date, the owner's words quoted>
```

## Definition of done

One per project kind (see [project kinds](project-kinds.md)). A task or milestone that does not meet it is not done, whatever its stage says. "Written, not verified" is a legitimate state; "done" is not a claim the builder may make about its own work.

## RAID log

One table (a knowledge article section, or tasks tagged risk / issue / decision):

| ID | Type (Risk, Assumption, Issue, Decision) | Statement | Owner | Date | Impact / likelihood | Response or decision | Status |

A decision row quotes who decided and when. Risks rated High escalate to the owner at once.

## Milestone plan

3-8 dated checkpoints, each with an exit condition someone can verify. Not a Gantt chart of every task; the tracker's milestones and dependencies hold the detail.

## Status update

```markdown
Status: on track | at risk | off track | on hold | done   ·   Progress: <n> %
Moved since last update: <3-5 bullets with task links>
Next: <what finishes before the next update>
Top risks: <up to 3, with RAID IDs>
Decisions needed from the owner: <none, or each with a recommendation>
```

## Change request

Any change to scope, appetite, a milestone date or a tolerance: what changes, why, impact on time/effort/quality/risk, options with a recommendation, and the owner's decision quoted. For production IT changes add the change type (standard, normal, emergency), rollback and window.

## Closure

What shipped against the charter, acceptance evidence (links), open items and who took them, 3-5 lessons (one line each: what happened, what we change). Final status update "done"; archive the project once handed over.
