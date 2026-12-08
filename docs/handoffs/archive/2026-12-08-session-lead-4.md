Title: Sprint 4 - review tier3, A22 restart
# Sprint 3 lead note, part 2 (2026-12-08)

## Needs user first
- Sign off docs/GOAL.md (draft) and answer its 2 Questions: which real project goes first; A22 yes/no.
- A22 needs an OS scheduler job registered on this machine: the next session writes the script only.

## Done (branch feature/tier3-metrics, pushed)
- A15 test: scripts/test_session_metrics.py, 27 checks (msg id once with max usage, image 1.5k, idle rewrite,
  error kinds, typed vs peer, subagent types from meta/record/unknown, --block, --anonymise, --since).
- A16: skills/goal-setting, new templates/docs/GOAL.md (Status, Done when with checked by + target, Milestones).
- A17: skills/method-improve (user level, installed), EXPERIMENTS.md rewritten with entry format and Baseline.
- session-end: step 10 pastes `session_metrics.py --block`; step 11 writes `Goal progress:`; step 2 runs the
  suite through heavy_lock; step 9 points at method-improve.
- A21: scripts/heavy_lock.py + test (6 checks: serialises, exit code, killed holder, max wait, usage).
- A18: skills/session-attachments (user level, installed) + scripts/share_file.py + test (9 checks).
- docs/GOAL.md drafted for this repo; criteria 1-2 ticked after running their checks.
- Decisions (autonomous): goal-setting is per project; method-improve and session-attachments are user level
  (install.sh SHARED_SKILLS, project_sync SKIP_SKILLS). GOAL.md left as draft: sessions never sign off for the user.

## In flight
- Nothing.

## Next
1. Review the whole feature/tier3-metrics diff against main (`git diff main...HEAD`) with feature-review; fix
   high findings. Watch: share_file secret patterns, heavy_lock on POSIX (flock untested here).
2. A22: write scripts/budget_restart.py (open an orchestrator tab via handoff_tab unless HANDOFF_STOP exists or
   an orchestrator transcript changed in the last 15 min) + test with a fake CC_CLAUDE_HOME. Do NOT register the
   scheduler job; write the exact schtasks/cron line for the user.
3. Then stop the chain unless the user has answered Needs user (criteria 4-6 need a real project).

## Checks: 5 self-tests ALL PASS (hooks, handoff_tab, session_metrics, heavy_lock, share_file); install.sh
--dry-run exit 0. Commits 42a7511 796d3f2 6067dd6 2734f47 d229d0a 949ae1c.

## Metrics
Cost: 482k input-eq (~$1.62 list); peak context 93k; spend above 150k 0
Agents: none; errors: cwd drift 1
Typed messages 0; peer messages out 1; cache idle rewrites 0
review findings 0/0/0 | checks 5/0 | guard warnings 0
Goal progress: 2/6; self-tests and installer criteria met; next: criterion 3 after review (Sprint 4)

## Rules learnt this sprint
- `cmd | tail -1 && git commit` hides a failing check: tail's exit code wins. Use `set -o pipefail` (or drop the
  pipe) before chaining a check into a commit. 2734f47 went out with 2 false-positive findings; fixed after.

## Peers
- None. Handed off to a new tab via session-handoff (chain 3).
