# Research behind the framework

Web research by an agent on 2026-12-01 for this skill; the framework in SKILL.md is the opinionated result.

All sources read 2026-12-01. Limits: PMBOK 7, PRINCE2 7, ISO 21502 and ITIL 4 are paywalled, so only secondary summaries were reachable. Where a point rests on those, it is marked (secondary). Odoo 20 pages were not all reachable; Odoo 17/18/19 docs were used and must be re-checked on the 20 instance.

## Sources
1. Scrum Guide 2020 - https://scrumguides.org/scrum-guide.html (2026-12-01)
2. Kanban Guide (2020 and 2025.5 editions) - https://kanbanguides.org/english/ (via search summary, 2026-12-01)
3. Shape Up, "Principles of shaping" (appetite, circuit breaker) - https://basecamp.com/shapeup/1.2-chapter-03 (2026-12-01)
4. PRINCE2 tolerances/principles (secondary: Wikipedia and course notes) - https://en.wikipedia.org/wiki/PRINCE2 ; https://inf.u-szeged.hu/kurzusleirasok/PMTananyag/22_principles.html (2026-12-01)
5. PMBOK 7 structure (secondary: reviews) - https://www.knowledgetrain.co.uk/project-management/pmi/project-management-body-of-knowledge-pmbok (2026-12-01)
6. ISO 21502:2020 scope/structure - https://www.iso.org/standard/74947.html ; https://blog.ansi.org/ansi/iso-21502-2020-project-management-guidance/ (2026-12-01)
7. ITIL 4 change enablement (secondary) - https://itsm.tools/change-enablement/ ; https://docs.aws.amazon.com/wellarchitected/latest/change-enablement-in-the-cloud/change-enablement-in-itil4.html (2026-12-01)
8. Stage-Gate / Cooper gate criteria (secondary) - https://www.mindtools.com/?p=57792 ; https://asana.com/resources/stage-gate-process (2026-12-01)
9. Toward Agentic Software Project Management (arXiv 2601.16392, Jan 2026) - https://arxiv.org/html/2601.16392v1 (2026-12-01)
10. Planview, agentic AI in PM (vendor, directional) - https://www.planview.com/?p=40204 (2026-12-01)
11. Odoo 18 Project dashboard / project updates - https://www.odoo.com/documentation/18.0/applications/services/project/project_management/project_dashboard.html (2026-12-01)
12. Odoo 19 Task stages and statuses - https://www.odoo.com/documentation/19.0/applications/services/project/tasks/task_stages_statuses.html (2026-12-01)
13. Odoo 19 Task dependencies - https://www.odoo.com/documentation/19.0/applications/services/project/tasks/task_dependencies.html (2026-12-01)
14. Odoo 19 Recurring tasks - https://www.odoo.com/documentation/19.0/applications/services/project/tasks/recurring_tasks.html (2026-12-01)
15. Odoo 19 Project templates - https://www.odoo.com/documentation/19.0/applications/services/project/project_management/project_templates.html (2026-12-01)
16. Odoo 19 Project milestones - https://www.odoo.com/documentation/19.0/applications/services/project/project_management/project_milestones.html (via search summary, 2026-12-01)
17. Odoo 19/20 Planning - https://www.odoo.com/documentation/20.0/applications/services/planning.html (via search summary, 2026-12-01)
18. Odoo 19 Project overview (sub-pages list) - https://www.odoo.com/documentation/19.0/applications/services/project.html (2026-12-01)

## 1. Common lifecycle and what differs per kind

Every framework reduces to the same loop. ISO 21502 (2020) frames project practice as pre-project, oversee/direct, initiate, manage delivery, close or terminate, with decision points and gates and with change control and benefits management as explicit practices [6]. PRINCE2 adds "manage by stages": the board decides at each stage boundary whether to continue, after the manager refreshes the business case, risks and next-stage plan [4]. PMBOK 7 dropped fixed process groups for 12 principles and 8 performance domains, and stresses tailoring to the development approach (predictive, agile, hybrid) [5]. Scrum's empiricism (transparency, inspection, adaptation) [1] and Kanban's flow focus [2] give the execute/monitor mechanics.

Minimal shared lifecycle: **Initiate -> Plan -> Execute -> Monitor/Control (continuous) -> Close**, with a go/no-go decision at the end of Initiate and at each stage boundary.

Differences per kind:
- **Software:** Plan is a prioritised backlog plus a goal; execute in short timeboxes or continuous flow (Scrum sprint of at most one month [1], or Kanban pull with flow metrics [2]). Gate = release. Definition of Done is the quality bar [1]. Shape Up's appetite (time budget first, scope flexes) and circuit breaker (unfinished work is not extended by default) suit fixed-capacity agent builders [3].
- **Product development:** Stage-Gate: stages of work separated by gates; each gate has must-meet knock-out criteria (yes/no) and should-meet scored criteria, and ends in Go, Kill, Hold or Recycle with an approved plan for the next stage [8]. Stage = Odoo project stage or milestone.
- **Internal/IT:** Behaves like PRINCE2 with few stages plus ITIL change control: each production-touching step is a change with type (standard = pre-approved template, normal = assessed, emergency = expedited then documented) and a change authority that can be a person, a team or an automated rule depending on risk [7]. Needs rollback plan and cutover window.

## 2. Mandatory artefacts, kept lean

Rule: one page each, living in one place (the project and its Knowledge article), never duplicated.
- **Charter / one-pager:** goal and benefit (why), owner and sponsor, scope in/out, appetite (time and effort budget [3]), key milestones, tolerances (section 4). PRINCE2's "continued business justification" and ISO's business case [4][6] reduce to: why, how much, what "good" means.
- **Scope and acceptance criteria:** on the charter and on each deliverable; testable statements.
- **Definition of Done:** a formal, shared quality bar; work not meeting it cannot be released or shown and returns to the backlog [1]. Keep one DoD per project kind (below).
- **RAID log** (risks, assumptions, issues, decisions): one table; each row has owner, date, status. Decisions carry who decided and when (audit trail). PRINCE2 and PMBOK both rest on managing risk and uncertainty as continuous work [4][5].
- **Stakeholder/RACI:** one row per deliverable or decision: who is Responsible, Accountable (exactly one), Consulted, Informed. Maps to PRINCE2 "defined roles" [4].
- **Milestone plan:** 3-8 dated checkpoints, each with a verifiable exit condition; not a Gantt of every task.
- **Status report:** snapshot at a fixed cadence with RAG (on track/at risk/off track), progress, top risks, decisions needed. See cadence in section 6.
- **Change control:** any change to scope, appetite, a milestone date or a tolerance is logged with impact and approved by the level that owns that tolerance [4][6]. For production IT changes use the ITIL types [7].
- **Closure / lessons learned:** short; what shipped versus the charter, acceptance evidence, open items handed over, 3-5 lessons. PRINCE2 lists "learn from experience" as a principle [4]; the Scrum retrospective is the same habit [1].

## 3. Task hygiene

- **Decomposition:** a task is one outcome, one owner (a person or one named agent), starts with a verb, has a testable acceptance criterion, and fits in roughly one working day to three days. If larger, split into sub-tasks or promote to a parent. Scrum links work items to a goal and DoD [1]; Kanban expects items to be right-sized so they do not age [2].
- **WIP limits:** Kanban's core practice is limiting work in progress and watching work item age against a service level expectation (for example "85% of items finish within N days") [2]. The 2025 edition is less prescriptive about the term but keeps the intent. Suggested: per-owner WIP of 2-3; per-repository at most 3 asks in progress.
- **Dependencies:** record them in the tracker, not in prose. In Odoo a successor is automatically "Waiting" until predecessors are Approved, Cancelled or Done [13].
- **Blocked:** a blocked task gets a reason, an unblocker (named person) and a date; it does not count as progress. Escalate after the SLE or a set number of days.
- **Estimation:** use appetite and timeboxes for projects (time fixed, scope variable) [3]; use cycle-time history and SLE percentiles for flow [2]. Do not estimate each task in points. Estimate only milestones, coarsely (S/M/L or weeks).
- **Hygiene check:** every open task has owner, stage, next action, acceptance criterion. Anything untouched for 7 days is reviewed.

## 4. Governance and tolerances

PRINCE2 delegates by tolerance: the board sets tolerances for time, cost, scope, quality, risk and benefits at project and stage level; the manager acts within them and escalates only a forecast breach to the level that delegated authority; work package tolerance sits one level lower [4]. That is management by exception. Stage-Gate and ISO gates [6][8] give the points where the owner decides. ITIL puts change authority proportional to risk [7].

Proposed split for agents (secondary-source basis for PRINCE2/ITIL, adapt):
- **Agent decides alone (inside tolerance, reversible):** task breakdown, ordering within a milestone, assignment among agents, tags/stages, re-planning within +/-10% of appetite, standard changes with a pre-approved template, status wording, closing tasks that pass their stated acceptance check, RAID entries.
- **Agent proposes, owner approves:** any forecast breach of a tolerance (time, effort, scope, quality, risk, benefit), a change to a milestone date or gate criteria, Go/Kill/Hold/Recycle at a gate, new or changed requirements, normal and emergency changes to production, anything irreversible, external sends, spending, and "done, verified" on a deliverable.
- **Always escalate immediately:** a risk that threatens a legal, security or data-protection obligation; a conflict between agents' outputs [9]; an agent unable to verify a result.

## 5. AI agents acting as project manager (2025-2026)

Evidence base is thin; most is vision-level or vendor writing [9][10].
- The Jan 2026 arXiv roadmap casts agentic PM as an intern-level assistant: a coordinator delegates to specialist agents and returns results for human review; accountability stays with the human manager; full autonomy is deliberately excluded; it proposes graduated autonomy modes, human approval before outputs are executed or sent, human power to halt at any time, escalation of agent conflicts, and a central governance log of outcomes, feedback and decisions [9]. Named risks: unclear accountability, misplaced trust, hallucinated content, over-reliance, leaking confidential data [9].
- Practitioner reports say most enterprise deployments are recommend-then-approve [10].
- No source found on agent-maintained tracker as single source of truth; the following are design conclusions, not findings.

Rules to adopt:
1. **Tracker is the single source of truth.** State exists only in the Odoo project/task; chat, files and memory point to it. An agent reads the tracker at session start and writes state changes before ending a session.
2. **Verification before "done".** Done needs evidence attached to the task (test output, screenshot, link) against the acceptance criterion; the verifier is a different session than the builder. Matches the DoD idea [1] and the "hallucination" risk [9].
3. **Audit trail.** Every stage change, decision and approval is written to the task chatter with who/when/why; owner approvals quote the owner's words.
4. **Human-in-the-loop by tolerance,** not by habit (section 4).
5. **No status spam.** One scheduled update per project per cadence; event-driven messages only for exception (breach, block over limit, decision needed). Agents must not post an update when nothing changed. This is PRINCE2 exception reporting [4].
6. **Many parallel asks.** Register each ask as a task on intake, cap WIP, rank by value and deadline, and park the rest in the backlog with an explicit "not started" state. Finish before starting (Kanban pull [2]).
7. **Honest status words.** Distinguish "written, not verified" from done. Tie RAG to rules (below), not agent optimism.

## 6. Mapping to Odoo (17-20)

Facts verified in docs:
- Task stages are the kanban columns, project-specific unless shared; Odoo ships no defaults; five fixed statuses exist inside stages: In Progress, Changes Requested, Approved, Canceled, Done; Changes Requested and Approved reset when the stage changes; Done and Canceled close the task [12].
- Dependencies are enabled per project (Settings, Task Dependencies); "Blocked by" tab; successor shows Waiting until predecessors are Approved/Cancelled/Done; Gantt drag to link [13].
- Project updates: snapshot with status On Track / At Risk / Off Track / On Hold / Done (colour dot on the kanban card), manual progress %, author, date, rich-text description; the dashboard shows tasks done, timesheet hours, planned hours, burndown, milestones (red when past due), profitability for billable projects [11].
- Milestones: reached automatically when all linked tasks are Done or Cancelled; red in Gantt when past deadline [16].
- Recurring tasks: next one is created when the current is Done/Canceled; copies name, description, assignees, tags; does not copy subtasks, timesheets or milestones [14].
- Project templates: convert a project (archives the original, so duplicate first); copies stages, tasks, sub-tasks, settings; planned dates kept as offsets; project roles per task are assigned when creating a project [15].
- Planning: shifts for human or material resources, linkable to a project; published to notify employees [17].
- Not verified (page not reachable): sub-task page details, Knowledge, Timesheets, tags. Check on the Odoo 20 instance. A project's stage (project-level stages) exists in Odoo 17+ but was not confirmed in the fetched pages.

## Recommended framework

**Principle:** tailor, keep one page per artefact, escalate by exception, verify before done [4][5].

**Lifecycle (all kinds):** Initiate (charter + go) -> Plan (milestones, RAID, DoD) -> Execute (flow with WIP limits) -> Monitor (weekly update, RAG rules) -> Close (acceptance, lessons). Gate = owner decision after Initiate and at each milestone designated as a gate.

**Cadences:** daily - agents read the tracker, no post unless something changed; weekly - one project update per active project (status + RAG + progress + top 3 risks + decisions needed); at each gate - gate pack and owner decision; at close - lessons within 5 working days.

**RAG rules (not opinion):** Green = no tolerance forecast to be breached and no blocker older than 3 days. Amber = a tolerance forecast to be breached by up to 20%, or a blocker over 3 days, or an acceptance check not yet run. Red = tolerance breached or a decision overdue; owner must decide.

**Default tolerances (owner may override on the charter):** time +/-15% of appetite per milestone; effort +/-20% of the budget; scope - nothing added or removed without approval; quality - DoD never relaxed by the agent; risk - any new High risk escalates.

**Per-kind definitions:**
- *Software:* charter includes repo, goal, appetite. Backlog in stages New -> Ready -> In progress -> In review -> Verified -> Released. DoD: merged, tests pass, deployed where it applies, checked on the real system by a separate session. Release = milestone.
- *Product development:* stages Concept -> Design -> Prototype -> Test/validation -> Launch with gates as milestones; each gate has 3-6 must-meet criteria and 3-5 scored criteria, outcome Go/Kill/Hold/Recycle recorded as a decision in RAID [8]; Kill and Hold are legitimate outcomes, not failures.
- *Internal/IT:* stages Plan -> Rehearse (staging) -> Cutover -> Hypercare -> Closed. Every production step is an ITIL change with type, risk, rollback, and window [7]; staging-first; production steps by owner approval unless a standard change.

**Odoo mapping table**

| Practice | Odoo feature | Rule |
|---|---|---|
| Project = charter | Project + description or linked Knowledge article | One article per project: charter, scope, DoD, RACI |
| Project kind | Project tags or project template per kind | Three templates (software, product, IT) with stages and starter tasks [15] |
| Stage / flow | Task stages (kanban) [12] | Same names per kind; Done only via status Done with evidence |
| Done / Blocked / Review | Task status (Approved, Changes Requested, Done, Canceled) [12] | Approved = verified by separate session; Changes Requested = rework |
| Dependencies / blocked | Task dependencies, "Blocked by" [13] | Enable on every project; a free-text blocker is not enough |
| Decomposition | Sub-tasks | Parent = deliverable; child = one owner, one acceptance criterion |
| Milestones and gates | Project milestones [16] | Gate = milestone with linked tasks; reached when linked tasks closed, plus owner decision logged |
| Status report | Project update (status + progress + text) [11] | One per week per active project; RAG from rules above |
| RAID | Knowledge table in the project article, or tasks tagged risk / issue / decision | Decisions logged in chatter with approver |
| Change control | Task type tag "change" + activity for owner approval | Needed for scope, date, production changes |
| Audit trail | Chatter messages, activities | Evidence links on task before Done |
| Capacity / WIP | Planning shifts [17], assignee filters | WIP per assignee shown on kanban |
| Effort tracking | Timesheets | Optional for agents; required if effort tolerance is used |
| Routines | Recurring tasks [14] | Weekly update, monthly review, standard changes |
| Closure | Final project update (status Done) + lessons in Knowledge | Archive project after handover |

Open per organisation: confirm default tolerances and gate criteria; check the Odoo version's UI.

