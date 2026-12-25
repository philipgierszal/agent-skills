# Configuration

A JSON file with no secrets. Default `.agents/odoo-project.json` (relative to the working directory) or the path in `$ODOO_PROJECT_CONFIG` or `--config`.

```json
{
  "default_environment": "staging",
  "audit_log": "~/.odoo-project/audit.jsonl",
  "backlog_stages": ["To do", "Done", "Cancelled"],
  "template_projects": [3, 7],
  "limits": {"wip_per_user": 3, "update_every_days": 7, "blocked_days": 3, "stale_days": 7},
  "policy": {},
  "environments": {
    "staging": {
      "url": "https://example-staging.odoo.com",
      "db_pattern": "example-[a-z0-9_-]+-\\d{6,}",
      "expected_login": "agent",
      "policy": {"project_create": "auto", "project_settings": "auto", "member_change": "auto"},
      "credential": {"provider": "keepass", "adapter_dir": "~/.example/credentials",
                     "service": "odoo_agent", "entry_uuid": "0123456789abcdef0123456789abcdef"}
    },
    "production": {
      "url": "https://example.odoo.com",
      "db": "example-main-123456",
      "expected_login": "agent",
      "credential": {"provider": "keepass", "adapter_dir": "~/.example/credentials",
                     "service": "odoo_agent", "entry_uuid": "0123456789abcdef0123456789abcdef"}
    }
  }
}
```

| Key | Meaning |
| --- | --- |
| `environments.<name>.url` | Odoo base URL. |
| `db` / `db_pattern` | The database name, or a regular expression to find exactly one database on the server's database list or login page (Odoo.sh staging databases change name with every build). |
| `expected_login` | The agents' Odoo login; the script refuses to work if the credential logs in as anyone else. |
| `credential.provider` | `keepass`: imports `keepass_access.read_login(service, entry_uuid=…)` from `adapter_dir` (the workstation's KeePassXC adapter; see `keepassxc-agent-secrets`), held in memory only. `env`: reads `login_var` and `password_var` from the environment (sandboxes only). `prompt`: asks for the password interactively. |
| `policy` (top level and per environment) | Overrides of the action modes `auto` / `owner` / `deny`; per-environment values win; `delete` is always `deny`. |
| `limits` | WIP per user, days between status updates, days a task may wait on a dependency, days before an untouched task is flagged. |
| `template_projects` | Project ids that are templates: `projects` marks them, `health` skips them. |
| `policy.time_log` | Set to `deny` where agents must not log time (for example when the agents' user has no employee). |
| `backlog_stages` | Stage names that do not count as work in progress and are not flagged as stale (backlog, done, cancelled). |
| `link_prefixes` | URL prefixes (end each with `/`) whose `<a href="URL">label</a>` stays a link in descriptions and status texts; other links are escaped. Default none: no links. |
| `task_commands` | Project id → the command that makes a task there, e.g. `{"12": "python3 scripts/card.py save"}`. `create-task` refuses such a project and names the command. Default none. |
| `audit_log` | Append-only JSON lines: time, environment, user, action, model, ids, values, the owner's quoted approval, read-back result. |
