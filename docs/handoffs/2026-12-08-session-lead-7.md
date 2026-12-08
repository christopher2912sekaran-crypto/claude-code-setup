Title: Sprint 7 - first real project setup
# Sprint 6 lead note (2026-12-08)

## Needs user first
- Pick the first real project (GOAL criteria 4-5); the chain stopped here because every next task needs this.
- Review branch feature/tier3-metrics, then tick GOAL criterion 3 (parts A-E: all built and checked, see
  docs/brief-audit.md incl. the new part E table).
- Rerun `bash install.sh` so changed skills reach ~/.claude (session-handoff, workspace-resume, orchestrate).
  Add `--away` only if you want away mode; mail settings are yours (`away_mail.py env`).
- Close two test tabs by hand: claude-code-setup-75 (earlier) and the new empty "Claude Code" tab in the
  "Acadia Assignment Claude" window (E3 test, D-6; not closed by title because your own tab has the same title).
- Optional allow rules in README; A22 scheduler job still deferred.

## Done (branch feature/tier3-metrics)
- Review of A19/A20 code (git diff ad81ffe..HEAD -- scripts hooks skills): 3 findings, all fixed.
  - away_mail.py: a self-addressed notice in the inbox would match as its own reply. Notices now carry
    `X-Claude-Away`; tagged mail is skipped (D-5). New test check.
  - away_mail.py serve: an SMTP/IMAP error ended the loop; now retried next interval.
  - workspace-resume: `Mode: autonomous` went to every member; now only to `chain` members.
- Part E: E3 two-window test done live (open claimed by the other window's bridge, wait-new found the session,
  no tab here); recorded in README. E4 baseline was already in EXPERIMENTS.md. Part E table in brief-audit.
- decisions.md D-5, D-6.

## In flight
- Nothing.

## Next
1. With the user's project: `project-setup` there, then a 3+ session chain (GOAL 4-5).
2. Nit, not fixed: workspace_status "Done since" lists every done board row (rows have no date).

## Owed checks
- heavy_lock on POSIX still untested.

## Checks: 8 self-tests ALL PASS; install.sh --dry-run exit 0; commits 0e09020 be9563e + this note
## Metrics
Cost: 258k input-eq (~$0.93 list); peak context 79k; spend above 150k 0
Agents: none; errors: none
Typed messages 0; peer messages out 1; cache idle rewrites 0
review findings 3/3/3 | checks 8/0 | guard warnings 0/0
Goal progress: 2/6; none ticked (criterion 3 ready for the user's review); next: criteria 4-5 (needs project)

## Rules learnt this sprint
- Never close tabs by title in a window you don't own: default titles repeat.

## Peers
- None. Chain 5 -> 6; stopped (next task needs the user), no handoff.
