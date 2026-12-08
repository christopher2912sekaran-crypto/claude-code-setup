# Claude Code working method

A lead session plans and decides; cheap, tool-limited agents read and edit; every task ends in a short handoff note; a hook warns before the context gets too big; every session ends with the same routine. This repo holds the method's generic parts. Nothing here names a project or a machine path: paths are filled in at install time.

## Install (once per machine)

```
bash install.sh            # or: bash install.sh --dry-run
```

It finds Python, runs the hook self-tests, copies the shared skills (`project-setup`) to `~/.claude/skills/<name>/` with `{{CCO_PATH}}` filled in (each file written to `.new`, then moved), and registers the hooks in `~/.claude/settings.json` (backup first, safe to rerun). It also copies the `session-handoff` skill and installs the handoff bridge extension into `~/.vscode/extensions/cco.handoff-bridge-<version>/` (`--no-bridge` skips it); reload every VS Code window afterwards. `--all` also installs the per-project skills and agents at user level; those then shadow a project's adapted copies. Restart Claude Code afterwards. Rerun it after moving this repo.

**Add these allow rules yourself** to `permissions.allow` in `~/.claude/settings.json` (the installer does not touch permissions; sessions must not edit their own permissions):

```json
"SendMessage",
"Bash(git push origin <working-branch>)"
```

`SendMessage` is needed because a message that triggers the title hook was otherwise treated as a bypass. Add one push rule per working branch; never one for all branches, never `--force`.

**Also worth allowing** (each call the auto-mode classifier reviews takes ~5 s longer than one an allow rule matches; Edit 6.8 s vs 1.6 s): read-only git (`Bash(git status:*)`, `Bash(git diff:*)`, `Bash(git log:*)`, `Bash(git show:*)`), the same under `git -C <repo>` (it needs its own patterns), and Edit and Write under your project roots (check the path form in the Claude Code permissions docs; absolute paths differ from project-relative ones). If sessions start local dev servers, allow stopping the ones they started (e.g. `taskkill` by PID); otherwise auto mode refuses it.

**Unattended runs** (handoff chains, away mode):
- Keep the machine awake (e.g. `powercfg /change standby-timeout-ac 0` while plugged in). A sleeping laptop stalled runs for 9 h in 3 days.
- Raise the client's API retry count (an environment variable in Claude Code's settings docs; name unverified here) so a network error does not leave a session idle until someone types. `scripts/budget_restart.py` is the outside restart after the daily budget reset.

**Skill or hook changes** reach only sessions started afterwards: a running session keeps the skill text it loaded at start.

## Set up a project

In a session in the project: "set up this project with the method" (the `project-setup` skill). Rerun it to pull method updates into the project; files the project changed are merged, never overwritten.

## Layout

| Path | What |
|---|---|
| `templates/CLAUDE.md` | Project CLAUDE.md: sources of truth, working rules, safety, testing, commands |
| `templates/docs/` | HANDOFF, GOAL, inventory, decisions, design-guide, handoffs/archive |
| `templates/workspace-repo/` | Multi-repo effort folder: WORKSPACE.md, RESUME_LOG.md (A19, part D) |
| `templates/workspace/` | Git-ignored scratch folder for long output, logs, screenshots, snapshots |
| `agents/` | searcher (haiku), worker, reviewer, design-reviewer, tester (sonnet) |
| `skills/` | handoff, spec-keeper, feature-review, design-review, session-end, goal-setting (copied per project); project-setup, session-handoff, method-improve, session-attachments, workspace-resume, orchestrate (user level) |
| `bridge/` | VS Code extension: opens and closes Claude tabs in the window whose workspace holds the requested root |
| `hooks/context_guard.py` | Soft (120k) / hard (180k) context warnings; PostToolUse + UserPromptSubmit |
| `hooks/session_title.py` | `Title: <name>` in a prompt names the session and updates `## Live session` in docs/HANDOFF.md |
| `scripts/` | project_sync, staged_check, install_settings, install_skills, test_hooks; handoff_tab (bridge client), open_tab.ps1 (Windows fallback), test_handoff_tab; session_metrics (cost, context, agents, errors per session), test_session_metrics; heavy_lock (one full suite or build per machine), test_heavy_lock; share_file (files for another session), test_share_file; budget_restart (daily restart after the 00:00 UTC budget reset, run by an OS scheduler job), test_budget_restart; workspace_status (multi-repo effort digest, next board row, format check, new effort), test_workspace_status; away_mail (A20 mailer), test_away |
| `learnings/` | Dated lessons behind the rules |
| `EXPERIMENTS.md` | Metrics baseline and method experiments (entry format, limits, verdicts); run by `method-improve` |

## Hooks

Registered at user level only. A hook registered at both user and project level runs twice.

- `context_guard.py`: PostToolUse with matcher `Read|Bash|Grep|Glob|WebFetch|Agent|Task|mcp__.*` (heavy tools only: on every tool call it cost ~0.6 s median, p90 4.5 s), plus UserPromptSubmit. Runs as `python -I -S`. Env: `CC_GUARD_SOFT`, `CC_GUARD_HARD` (e.g. `100k`), `CC_GUARD_OFF=1`. Log: `<temp>/cc_context_guard.log`.
- `session_title.py`: UserPromptSubmit. Log: `<temp>/cc_session_title.log`.

Self-test: `python scripts/test_hooks.py`.

## Away mode (A20, opt-in)

`bash install.sh --away` registers `hooks/away_notify.py` on Stop, PermissionRequest and PreToolUse(AskUserQuestion). While `~/.claude/AWAY` exists it queues one phone-sized mail per waiting session (headline of 10 words or fewer, up to 3 facts, `Needs you: <verb>`, a reply code) in `~/.claude/away_mail/outbox/`; it never sends. One mailer session runs `python scripts/away_mail.py serve --send` in the background: it mails the queue over SMTP, watches IMAP for a reply carrying a code, prints `REPLY <code> <session> <cwd>` and the text, and exits so the mailer can SendMessage that session. Without `--send` everything is a dry run (`sent/<code>.eml`). Settings come from the environment or `--env-file` (names: `python scripts/away_mail.py env`); they are yours to fill in. Self-test: `python scripts/test_away.py`.

## Handoff between sessions (Tier 2)

A lead session at the context guard hands its work to a fresh tab in the same window (`session-handoff` skill). The `vscode://` open link goes to the last-focused window, not the caller's, so each window runs the **bridge** extension: it writes a heartbeat to `~/.claude/handoff_bridge/windows/` every 3 s and acts on requests in `requests/` whose root is one of its workspace folders. The client is `scripts/handoff_tab.py` (`open`, `close`, `close-self`, `windows`, `wait-new`); exit 2 means no bridge window, and on Windows `scripts/open_tab.ps1 -Folder <name>` is the fallback (it refuses to open if it cannot focus the right window).

**Permission mode for new tabs:** leave the VS Code setting `claudeCode.initialPermissionMode` unset. Any value wins over everything else, and it has no auto option. Pick Auto once by hand in any tab's mode picker; new tabs then inherit it.

Self-test: `python scripts/test_handoff_tab.py`. The two-window check (open from one window, see the tab land in the other) needs a real VS Code. Done live 2026-12-08 (Sprint 6): `open` from the method window for the root of a second window was claimed by that window's bridge, `wait-new` found the new session with that root, and the asking window got no tab.
