# Claude Code working method

A lead session plans and decides; cheap, tool-limited agents read and edit; every task ends in a short handoff note; a hook warns before the context gets too big; every session ends with the same routine. This repo holds the method's generic parts. Nothing here names a project or a machine path: paths are filled in at install time.

## Install (once per machine)

```
bash install.sh            # or: bash install.sh --dry-run
```

It finds Python, runs the hook self-tests, copies the shared skills (`project-setup`) to `~/.claude/skills/<name>/` with `{{CCO_PATH}}` filled in (each file written to `.new`, then moved), and registers the hooks in `~/.claude/settings.json` (backup first, safe to rerun). `--all` also installs the per-project skills and agents at user level; those then shadow a project's adapted copies. Restart Claude Code afterwards. Rerun it after moving this repo.

**Add these allow rules yourself** to `permissions.allow` in `~/.claude/settings.json` (the installer does not touch permissions; sessions must not edit their own permissions):

```json
"SendMessage",
"Bash(git push origin <working-branch>)"
```

`SendMessage` is needed because a message that triggers the title hook was otherwise treated as a bypass. Add one push rule per working branch; never one for all branches, never `--force`.

## Set up a project

In a session in the project: "set up this project with the method" (the `project-setup` skill). Rerun it to pull method updates into the project; files the project changed are merged, never overwritten.

## Layout

| Path | What |
|---|---|
| `templates/CLAUDE.md` | Project CLAUDE.md: sources of truth, working rules, safety, testing, commands |
| `templates/docs/` | HANDOFF, GOAL, inventory, decisions, design-guide, handoffs/archive |
| `templates/workspace/` | Git-ignored scratch folder for long output, logs, screenshots, snapshots |
| `agents/` | searcher (haiku), worker, reviewer, design-reviewer, tester (sonnet) |
| `skills/` | handoff, spec-keeper, feature-review, design-review, session-end (copied per project); project-setup (user level) |
| `hooks/context_guard.py` | Soft (120k) / hard (180k) context warnings; PostToolUse + UserPromptSubmit |
| `hooks/session_title.py` | `Title: <name>` in a prompt names the session and updates `## Live session` in docs/HANDOFF.md |
| `scripts/` | project_sync, staged_check, install_settings, test_hooks |
| `learnings/` | Dated lessons behind the rules |
| `EXPERIMENTS.md` | Method changes being tried, each with a metric and expected move |

## Hooks

Registered at user level only. A hook registered at both user and project level runs twice.

- `context_guard.py`: PostToolUse with matcher `Read|Bash|Grep|Glob|WebFetch|Agent|Task|mcp__.*` (heavy tools only: on every tool call it cost ~0.6 s median, p90 4.5 s), plus UserPromptSubmit. Runs as `python -I -S`. Env: `CC_GUARD_SOFT`, `CC_GUARD_HARD` (e.g. `100k`), `CC_GUARD_OFF=1`. Log: `<temp>/cc_context_guard.log`.
- `session_title.py`: UserPromptSubmit. Log: `<temp>/cc_session_title.log`.

Self-test: `python scripts/test_hooks.py`.
