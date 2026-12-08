Title: Sprint 6 - review A19/A20, part E checks
# Sprint 5 lead note (2026-12-08)

## Needs user first
- Pick the first real project (GOAL criteria 4-5).
- Review branch feature/tier3-metrics, then tick GOAL criterion 3 (now: parts A-E).
- Rerun `bash install.sh` so the changed skills reach ~/.claude (session-handoff, new workspace-resume and
  orchestrate). Add `--away` only if you want away mode; mail settings are yours (`away_mail.py env`).
- Optional allow rules and machine settings now listed in README (read-only git, `git -C`, Edit/Write, dev-server
  stop, keep-awake, API retry count; its env var name is unverified).
- A22 scheduler job still deferred; leftover test tab claude-code-setup-75 to close by hand.

## Done (branch feature/tier3-metrics)
- Part B + C audit: docs/brief-audit.md (40 rules, 12 facts). Gaps fixed: B14, 15, 19, 22, 27, 29, 30
  (templates/CLAUDE.md, session-end), B31, 36, 37, 39 and C11 (README), C9 (session-handoff).
- Part D / A19: templates/workspace-repo (WORKSPACE.md, RESUME_LOG.md), scripts/workspace_status.py
  (status / next / check / new) + test (26 checks), skills workspace-resume and orchestrate, installed as shared.
- A20: hooks/away_notify.py (queues only, while ~/.claude/AWAY exists), scripts/away_mail.py (flush, serve, env;
  dry-run unless --send), test_away.py (20 checks), install.sh --away. Queue folder is ~/.claude/away_mail:
  `away` clashed with the AWAY flag on Windows (D-2).
- GOAL: criterion 1 = 8 self-tests; criterion 3 = parts A-E; A19/A20 out of Not in scope (D-1).
- docs/decisions.md started (D-1 to D-4; D-2 to D-4 autonomous).

## In flight
- Nothing.

## Next
1. Review this sprint's new code (workspace_status.py, away_notify.py, away_mail.py, install_settings --away,
   the two skills): one inline review of `git diff ad81ffe..HEAD -- scripts hooks skills`, severity gate, fix round.
2. Part E: E3 two-window test (open from the wrong window, tab lands in the right one) live, record the result in
   README; check that EXPERIMENTS.md has the E4 baseline (add it from session_metrics if missing).
3. Then mark brief-audit "part E" done; criteria 4-5 still wait on the project.

## Owed checks
- None beyond the review in Next 1. heavy_lock on POSIX still untested.

## Checks: 8 self-tests ALL PASS; install.sh --dry-run exit 0; staged_check PASS; commits b1a1468 7ae1253 a0f4e44 11326ea 0951663 + this note

## Metrics
Cost: 660k input-eq (~$2.34 list); peak context 124k; spend above 150k 0
Agents: none; errors: nonzero exit 1
Typed messages 0; peer messages out 1; cache idle rewrites 0
review findings 0/0/0 (review owed) | checks 8/0 | guard warnings 1/0
Goal progress: 2/6; none ticked (criterion 3 widened to A-E, awaits review); next: criteria 4-5 (needs project)

## Rules learnt this sprint
- Windows names ignore case: a file `AWAY` and a folder `away` in one directory collide.

## Peers
- None. Chain 4 -> 5.
