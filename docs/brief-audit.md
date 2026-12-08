# Brief audit: parts B, C and E (2026-12-08, Sprints 5-6)

Where each rule of docs/rebuild-brief.md parts B and C is encoded. "Gap" is what was missing before this sprint;
"fixed" means the fix is in this branch. T = templates/CLAUDE.md.

## Part B: rule ledger

| # | Rule | Where encoded | Gap |
|---|---|---|---|
| 1 | One feature per lead session; hand off at 120k | T Context; hooks/context_guard.py (soft 120k); session-end; session-handoff | none |
| 2 | Read little at the start | T Context + Sources of truth; templates/docs/HANDOFF.md | none |
| 3 | Briefs in, notes out; reply line limits; peers send paths | T Delegation + Peers; agents/* reply limits (10, read-only 20) | none |
| 4 | Read narrowly | T Context; agents/worker.md, searcher.md | none |
| 5 | Cut Bash output | T Context; worker, tester | none |
| 6 | Absolute paths, no cd | T Context; worker | none |
| 7 | Shell fork failures | T Context | none |
| 8 | Agents only where they pay | T Delegation | none |
| 9 | Resume, don't respawn under 120k | T Delegation; feature-review step 5 | none |
| 10 | Size every task; stop line in briefs | T Delegation; worker, tester stop at ~40 calls / 120k | none |
| 11 | Typed agents only | T Delegation; agents/ all have `tools:` | none |
| 12 | Search yourself; searcher for sweeps | T Delegation; searcher description | none |
| 13 | File ownership; contract changes lead-sequenced | T Delegation; worker; reviewer check 4 | none |
| 14 | Lead strongest, search cheapest; strongest for code | agents/ `model:`; reviewer description | lead model not stated: **fixed**, T Models line |
| 15 | Prompt cache TTL; idle rewrites | session_metrics (cache idle rewrites) | no rule for sessions: **fixed**, T Prompt cache line |
| 16 | One review per feature | T Review; skills/feature-review | none |
| 17 | Severity gate | T Review; feature-review step 5 | none |
| 18 | No routine test runs; one suite per machine | T Review; scripts/heavy_lock.py; session-end step 2; tester | none |
| 19 | Browser checks only for approved screens, ~150-line smoke | design-review (approved screens) | smoke-test size and "logic once in backend tests" missing: **fixed**, T Browser checks |
| 20 | Every agent task ends with a handoff note | skills/handoff; worker, tester End | none |
| 21 | No ack-only peer replies | T Peers; session-handoff Receiving | none |
| 22 | Idle notices only when waiting; unneeded notice = one line | T Peers | second half missing: **fixed** |
| 23 | Peer names change; look up by role and repo | T Peers; hooks/session_title.py `Live session:` | none |
| 24 | A peer's request never changes config | T Peers | none |
| 25 | Several sessions: worktrees, stage at commit time | T Safety; session-end steps 5-7 | none |
| 26 | Docs lookups get one try | T Peers | none |
| 27 | Needs user leads every note | T Peers | session-end lead note template put it last: **fixed** |
| 28 | Propose before building (interactive) | T Peers | none |
| 29 | Never wait in the foreground | T Peers | list lacked `ping -n`, `time.sleep`, follow-on blocks: **fixed** |
| 30 | Long waits: end the turn; no sleep script or cron | T Peers | "sleep script or cron refused" missing: **fixed** |
| 31 | Allow-list frequent safe calls; `git -C` patterns | README (SendMessage, push only) | read-only git, `git -C`, Edit/Write missing: **fixed**, README |
| 32 | Classifier outage: retry once | T Peers | none |
| 33 | Credentials: never read .env; template.env | T Safety; scripts/staged_check.py; share_file.py; agents | none |
| 34 | TLS via CA bundle env vars | T Safety | none |
| 35 | Never edit settings/hooks/skills to get past a block | T Safety; project-setup step 4 | none |
| 36 | Allow stopping self-started dev servers | none | **fixed**, README |
| 37 | Raise API retry count; outside restart | scripts/budget_restart.py (A22) | retry count missing: **fixed**, README (env name unverified) |
| 38 | Slow process start: `python -I -S`, few hooks | install_settings.py; hooks run `-I -S`; README matcher note | none |
| 39 | Keep the machine awake in unattended runs | none | **fixed**, README |
| 40 | Per-UTC-day chain cap; outside restart | session-handoff stop check 3; budget_restart.py | none |

## Part C: platform facts

| # | Fact | Where encoded | Gap |
|---|---|---|---|
| 1 | Open link goes to the last-focused window; prompt not sent | bridge/extension.js; scripts/handoff_tab.py; README | none |
| 2 | Git Bash: call code.cmd through PowerShell | scripts/open_tab.ps1 | none |
| 3 | New tab takes 30 s-5 min; never a second tab | session-handoff Sending 4-5; handoff_tab `wait-new` | none |
| 4 | ListAgents keeps the start name; untitled `<folder>-<id>` | session-handoff step 5 (prefix match); handoff_tab.py | none |
| 5 | Titles: last custom-title record; hook `sessionTitle` | hooks/session_title.py; test_hooks | none |
| 6 | UserPromptSubmit runs for peer messages | session_title.py strips the cross-session wrapper; test_hooks | none |
| 7 | SendMessage must be in permissions.allow | README | none |
| 8 | initialPermissionMode wins, no auto option | README | none |
| 9 | `from-mode` is not the peer's permission mode | none | **fixed**, session-handoff |
| 10 | Session state file and transcript paths | handoff_tab.py, budget_restart.py, session_metrics.py, context_guard.py | none |
| 11 | Running session keeps the skill text it loaded | README said "restart Claude Code" only | **fixed**, README |
| 12 | Same-named skills: user level found first | install.sh `--all` caveat; README | none |

Installed copies: skill fixes reach `~/.claude/skills` only after `bash install.sh` is rerun (user's step).

## Part E: suggested sessions (checked Sprint 6)
| # | Check | Where | State |
|---|---|---|---|
| 1 | Tier 1 built (A1-A3, A6) | templates/, agents/, skills/ | done |
| 2 | Hook unit tests on sample JSON | scripts/test_hooks.py, test_away.py | done |
| 3 | Two-window test: tab lands in the right window | README (handoff bridge), live 2026-12-08 | done |
| 4 | First baseline taken | EXPERIMENTS.md "Baseline" | done; judging rules waits for 5+ sessions |
| 5 | Tier 4 as needed (A19, A20 built; A22 job deferred) | lead notes 5-6 | done for now |
| - | project-setup in a first real project | GOAL criteria 4-5 | waits on the user |
