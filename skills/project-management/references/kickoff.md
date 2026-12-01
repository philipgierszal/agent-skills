# Kick-off: "look at this project and run it"

0. **Register the ask first**: give the owner's request a row in the organisation's asks register (number, type, where the work lives, status) and push it before any other work; the row is what step 7 links.
1. **Read** the repository or brief: README, charter or requirements if any, open issues, recent history. Read the site profile and the tracker skill's configuration. Check whether a tracker project already exists for it (search by name and by the asks-register row) — never create a duplicate.
2. **Classify** the kind (software, product, internal/IT; see [project kinds](project-kinds.md)). Mixed? Pick the kind of the main deliverable and borrow the other's checks.
3. **Draft the charter** ([template](artefacts.md#charter)) from what you read and the owner's words. Mark every guess "assumed: …".
4. **Ask once** (as pop-ups in the session the owner talks to; a side session never opens pop-ups — it lists its questions with options and a recommendation for the lead session to ask): one batch of multiple-choice questions covering everything still open (goal, scope in/out, appetite, acceptance, users, environment, tolerances, project creation). Recommendation first in each.
5. **Create** the tracker project from the kind's template once the owner said yes (the owner's words go into the tool's approval argument and the charter). Turn on milestones and task dependencies.
6. **Plan** the milestones and only the first milestone's tasks, each with one owner and an acceptance criterion. Record dependencies.
7. **Link both ways**: the asks-register row names the tracker project; the project description names the register row and the repository.
8. **First status update** (on track, progress 0 %, what happens next).
9. **Report** to the owner: Done (with links), Not done, Needs you. Then start the first task — no "shall I start?".

Repository additions for a software project: a short `docs/charter.md` that only links to the tracker project (the charter's single home is the tracker), and a line in the repository's agent instructions naming this skill and the tracker project.
