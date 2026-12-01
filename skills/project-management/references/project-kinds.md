# Project kinds

All kinds share the lifecycle in [SKILL.md](../SKILL.md). These are the differences. Stage names below are defaults; use the names the site profile's tracker already has.

## Software

- **Shape:** appetite first (time fixed, scope flexes), then continuous flow with WIP limits; a release is a milestone. Sprints only if the owner asks.
- **Stages:** To do → In progress → In review → Done (verified) | Cancelled. "In review" holds both code review and the separate verifier's check.
- **Definition of done:** merged to the main branch, the repository's checks and tests pass, deployed where it applies, and checked on the real system by a separate read-only session with evidence linked on the task.
- **Tasks:** one feature or fix each, named after the user-visible outcome; link the branch, pull request and asks-register row.
- **Typical milestones:** charter accepted, first usable slice on the test environment, release to production, hypercare ends.
- **Pairs with:** `delivery-lead` for each feature.

## Product development (stage-gate)

- **Shape:** stages of work separated by gates; each gate is an owner decision (go, kill, hold, recycle) with an approved plan for the next stage.
- **Stages (phases as parent tasks):** concept → preliminary design → budget estimate → detailed design → prototype → test and validation → launch / close.
- **Gates:** each gate milestone carries 3-6 must-meet criteria (yes/no) and 3-5 scored criteria agreed at the previous gate; the gate pack shows each with evidence. Organisation-specific gate names (for example a company's own gate numbers) come from the site profile.
- **Definition of done (per phase):** the phase's deliverables exist, are reviewed by the named reviewer, and the gate decision is recorded.
- **Tasks:** phases are parents; work items are sub-tasks with one owner each.

## Internal / IT

- **Shape:** few stages, staging first, every production step is a change.
- **Stages:** Plan → Rehearse (test environment) → Cutover → Hypercare → Closed.
- **Changes (ITIL 4):** *standard* = pre-approved template, the agent runs it; *normal* = assessed, owner approves; *emergency* = expedited, documented after. Each production change has a risk rating, a rollback plan, a window, and a read-back after it ran.
- **Definition of done:** rehearsed on the test environment, cut over in the window, read back on production, users confirmed, rollback no longer needed.
- **Typical milestones:** rehearsal passed, cutover done, hypercare ended, old system retired.
