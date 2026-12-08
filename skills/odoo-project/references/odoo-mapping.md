# The framework in Odoo Project

How the `project-management` framework maps onto Odoo 17-20 Project. Checked against the Odoo 18-19 documentation and an Odoo 20 Enterprise instance (2026-12-01); re-check on other versions.

| Framework | Odoo | Rule |
| --- | --- | --- |
| Project kind | Project template per kind (software, product, internal/IT) and a project tag | `create-project --template <id>` copies stages, tasks, sub-tasks and settings. |
| Portfolio stage | Project stages (setting "Project Stages") | e.g. Idea, Analysis, In progress, On hold, Done, Cancelled. |
| Charter, DoD, RAID | Project description, or one Knowledge article per project linked from it | One home; the repository only links to it. |
| Task flow | Task stages (kanban columns, shared or per project) | Same names per kind; read them live. |
| Progress | The task stage, not the state: `01_in_progress` is the default state of every open task | Move the stage when work starts; `health` flags Approved or Changes requested sitting in a backlog stage. |
| Done / review / rework / cancelled | Task state: In progress, Changes requested, Approved, Done, Cancelled; Waiting comes from dependencies | `Approved` = passed the separate check; `1_done` only with evidence in a comment. Changing stage resets Changes requested / Approved. |
| Dependencies, blocked | "Blocked by" (`depend_on_ids`), setting "Task Dependencies" | The successor shows Waiting until predecessors are done or cancelled. |
| Decomposition | Sub-tasks (`parent_id`) | Parent = deliverable or phase; child = one owner, one acceptance criterion. |
| Milestones and gates | Project milestones (setting "Milestones"), tasks linked by `milestone_id` | Reached when linked tasks are closed; a gate also needs the owner's decision recorded. |
| Status report | Project update (`project.update`): status On track / At risk / Off track / On hold / Done, progress %, text | One per cadence per active project; colour from the RAG rules. |
| Audit trail | Chatter (tracked fields, internal notes) | Owner approvals quoted in a note; the script also keeps its own log. |
| Effort | Timesheets (`account.analytic.line` on a task) | Required only when the charter uses an effort tolerance. |
| Capacity | Planning shifts, assignee filters | WIP checked by `health`. |
| Routines | Recurring tasks | Weekly status, monthly review, standard changes. |
| Closure | Final project update "Done", lessons in the Knowledge article, project archived | Archive, never delete. |

## Pitfalls

- `date_deadline` on tasks is a datetime in recent versions; the script compares the date part on read-back.
- Assigning users sends "you have been assigned" e-mails unless the context suppresses it; the script always does.
- Post an HTML note through the web client's route `/mail/message/post` (`thread_model`, `thread_id`, `post_data` with `body`, `message_type`, `subtype_xmlid`): it wraps the body in Markup server-side. `message_post(body_is_html=True)` over RPC works but logs a WARNING per call on Odoo 18+; without `body_is_html` the HTML shows as text.
- A project template's conversion archives the original: duplicate first.
- Odoo.sh staging database names change with every build: configure `db_pattern`, not `db`.
