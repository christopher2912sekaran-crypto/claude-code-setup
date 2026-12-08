# Goal

Status: signed off (user, 2026-12-08)
<!-- Drafted autonomously in Sprint 3 (2026-12-08) from docs/rebuild-brief.md. The user signs it off. -->

## Outcome
The working method is rebuilt from the brief, installs on this machine in one command, and has run a real
project through at least one autonomous handoff chain, with its cost measured.

## Done when
- [x] Self-tests pass - checked by: `for t in hooks handoff_tab session_metrics heavy_lock share_file budget_restart workspace_status away; do python scripts/test_$t.py | tail -1; done` - target: 8x ALL PASS
- [x] Installer runs clean - checked by: `bash install.sh --dry-run` - target: exit 0, every shared skill listed (`--all` adds the per-project ones)
- [ ] Brief parts A-E built - checked by: lead notes, `ls skills scripts` against part A (A1-A22), docs/brief-audit.md for parts B-C (no open gap), part E checks recorded - target: all present
- [ ] A real project set up with `project-setup` - checked by: `.claude/cco-copies.txt` exists in that project - target: yes
- [ ] One handoff chain of 3+ sessions in a real project - checked by: `python scripts/session_metrics.py --project <dir>` - target: 3+ sessions, each with a lead note
- [ ] Baseline taken and first experiment judged - checked by: EXPERIMENTS.md - target: an entry with a Result

## Milestones
- Sprint 3: criteria 1-3 (done in code; tick after the user reviews the branch)
- Sprint 4-5: criteria 4-5 (needs the user to pick the project)
- After 5 sessions on the method: criterion 6

## Not in scope
- Sending real mail before the user fills in the mail settings (A20 stays dry-run until then).

## Constraints
- Standard-library Python only; Windows + Git Bash first, POSIX should still work.
- Never merge or PR to main; the user does it.

## Questions for the user
- Which real project goes first for criteria 4-5?
- A22 scheduler job: registration deferred by the user (later).
