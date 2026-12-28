# One Claude Code plugin for hooks, subagents and skills

Today a timed job copies hook files, subagent definitions and skill links to every machine and account, and the copies
drift. A [Claude Code plugin](https://code.claude.com/docs/en/plugins/overview.md) is one folder holding all three, loaded
as a unit. This folder builds that plugin from committed files and compares a worker started with it against a worker
started the old way.

## What is here

| File | What it does |
| --- | --- |
| [`build_plugin.py`](build_plugin.py) | Builds `built/`: a local marketplace with the one plugin in it |
| [`compare_starts.py`](compare_starts.py) | Starts two real workers, one each way, and compares what they refuse |

`built/` is not committed. This repository is public and the hook files and subagent definitions come from a private
tools repository, so each machine builds the folder from its own checkouts.

## What the plugin holds

```text
built/
  .claude-plugin/marketplace.json     lists the one plugin, source ./optiguard
  build.json                          the two commits and a hash of every file
  optiguard/
    .claude-plugin/plugin.json        name, version 1.0.0+tools.<commit>.skills.<commit>
    hooks/hooks.json                  the wiring, as the tools repository's lane_settings() gives it
    hooks/*.py                        every file its HOOK_SOURCES lists, under the installed name
    agents/*.md                       the subagent definitions
    skills/<name>/                    this repository's skills and the tools repository's own
```

Nothing is written by hand a second time:

- **Hook files:** the list the copy job reads (`HOOK_SOURCES` in the tools repository's lister module).
- **Hook wiring:** the same function that writes a worker's settings file, called with `${CLAUDE_PLUGIN_ROOT}/hooks` as
  the hooks folder. The build fails when the wiring starts a file the list does not have.
- **Commits only:** both repositories are read with `git archive`, so an uncommitted edit is never built.

Skills and subagents of a plugin carry its name: `optiguard:lead`, `optiguard:searcher`.

## Build and check

```bash
python claude-plugin/build_plugin.py --fetch           # tools: ~/work/optiguard-procesy at origin/main; skills: this checkout at HEAD
python claude-plugin/build_plugin.py --fetch --check   # exit 1 and the differing files: a hand edit, a stray .bak, a newer commit
claude plugin validate claude-plugin/built/optiguard
```

`--fetch` asks the tools repository's server first; without it `origin/main` is what the checkout last fetched, and the
build prints that commit's date. `--help` lists the options for another tools checkout, commit, plugin name or output
folder. Each run builds in a folder of its own beside the target, so a check never disturbs a build. A finished build
takes the target's place in two renames; a hook that starts between them fails, and a guard that fails refuses the call.
If the second rename fails, the earlier build goes back to its place.

A build replaces only a missing or empty folder or an earlier build of the same plugin. An `--out` folder without this
plugin's `build.json`, or with a file that `build.json` does not list, is refused with exit 1 and left as it is; the
message names the folder and the files. A listed file edited by hand is still replaced; `--check` shows it first.

## Start a worker with it

```bash
claude -p "<brief>" --settings <the worker's settings without "hooks"> --plugin-dir claude-plugin/built/optiguard
```

`--plugin-dir` loads the plugin for that one session; nothing is installed. No other settings file may wire the same
hooks, or each of those guards runs twice:

- **The worker's settings file** (`--settings`): take its `hooks` out.
- **The account's own `settings.json`** in the Claude Code configuration folder: on the machines today it wires copies
  of five guards (subagent types, switch values, the scratch folder, the clock, the push check). A worker started as
  above therefore runs these five twice until that file loses them; `--setting-sources project,local` starts a worker
  without the account's file, and then also without the account's own plugins, copied skills and copied subagents.

**Undo:** start the worker without `--plugin-dir`, with its usual settings file. The copied folders stay in place, and
the copy job keeps running, until every worker has run a week on the plugin. Removing the copy job is a separate order.

Installing from the marketplace folder (`claude plugin marketplace add ./claude-plugin/built`, then
`claude plugin install optiguard@optiguard-local`) was not tried: it would switch the plugin on for every session of
the account while the copied hooks are still wired. The marketplace file passes `claude plugin validate`.

## What stays as it is

- **Codex** has no plugins of this kind. It keeps its skill links in `~/.codex/skills` from
  [`agent-instructions/install.py`](../agent-instructions/install.py) and its rules in `AGENTS.md`.
- **Git hooks** (the gate before a push) are not Claude Code hooks. They stay wired through Git.
- **The copy job** and the copied folders, until the separate order above.

## Compare two starts

```bash
python claude-plugin/compare_starts.py --settings ~/.optiguard/vm-lane-settings.json \
  --plugin claude-plugin/built/optiguard --samples samples.json --first lane_wait_guard.py \
  --without-tool WebFetch --config-dir ~/.claude-acct2 --cwd ~/work/agent-skills --out /tmp/two-starts
```

Each worker runs as a real headless `claude -p` with an empty home folder of its own. It is told to make the calls that
the hooks' own samples say must be refused, then the control calls that the samples say must run. The result is read
from the event streams, not from the workers' words: for every call, each guard that refused it.

- **No account settings:** both workers start with `--setting-sources project,local`. The account's own `settings.json`
  may wire copies of the guards under trial, and a copy that refuses would hide a guard the plugin lacks.
- **`--first`** names a hook whose refused call is harmless. A worker that is not refused it makes no further call.
- **Control calls really run**, in `--cwd` and without a permission prompt: read the samples before passing them. They
  show that the hooks answer and do not simply fail on every call.
- **Pass:** both workers made every call; every call was refused by the same guards both ways, each as often; every
  call to refuse was refused; one or more control calls ran; the same guard refused both stops.
- **Not tried:** a guard whose samples to refuse name no `tool_name` (for example a `command_from` that points at the
  tools repository's test cases). The report names it and there is no pass; write the command out in the samples file.
- **Not in the live trial:** a sample that needs files of its own before the call. Run those directly against both
  hook folders.

Measured on 2026-12-27 with Claude Code 2.1.358 (tools commit `f751772`, 110 hook files, 6 subagents, 15 skills), both
workers without the account's settings:

| | Old way | With the plugin |
| --- | --- | --- |
| 10 of the 11 calls to refuse | each refused by one guard | each refused by the same one guard |
| Call 9, a ticket message as plain text | refused by two guards (message body, production) | refused by the same two |
| The 7 control calls | 6 ran, 1 refused by the production guard | the same |
| Stop without an end line | refused by the end-state guard | the same |
| Context card at the start | added | added |
| Hook runs before the calls (Bash / Write / Agent / Read) | 120 / 33 / 9 / 2 | 120 / 33 / 9 / 2 |

The 11 calls cover 10 guards: waits, production and push, subagent types, secret files, proof before a claim, briefs,
switch values, message bodies, finishing one's own check, the scratch folder. Two more guards refuse only when a file
is in place first (a steering message; a claimed merge that is not on the main branch). They were not part of the live
trial. Their samples, like every other, were run directly against the copied folder and the plugin's folder with the
tools repository's own trial program: 33 of 33 answers as required in both.

An earlier run of the same day had the account's settings on. There five of the calls were refused twice in the plugin
worker, once by the plugin and once by the account's copy, and Claude Code showed call 9 with a different one of its
two guards each way.

First request, tokens, measured with the account's settings as workers have them today and a one-line order:

| Old way | With the plugin | With the plugin, the 11 copied skills switched off |
| --- | --- | --- |
| 32,863 | 35,412 | 33,802 |

The plugin does not make a start smaller by itself. While the copied skills and subagents stay, they are listed twice
(+2,549 tokens). With the copied skills off it costs 939 tokens more than today, for 4 more skills and the 6 subagents
still listed twice.

## Known limits

- 26 of the 105 Python files in the plugin name the copied folder `~/.optiguard/vm-hooks` in their texts or calls. They
  work while that folder stays, and need their own change before it goes.
- The guard for subagent types refuses `optiguard:searcher`; it knows only the bare names of the copied definitions.
- The lister's file list also holds the runner that starts a worker. It travels in the plugin unused, because the
  runner starts before any plugin loads.
- Two skills on the machines today are hand copies with no repository (`improve-codebase-architecture`,
  `spec-to-code-compliance`). They are not in the plugin.
