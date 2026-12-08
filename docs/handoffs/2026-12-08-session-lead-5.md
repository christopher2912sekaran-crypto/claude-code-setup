Title: Sprint 5 - brief parts B-E
# Sprint 4 lead note (2026-12-08)

## Needs user first
- Pick the first real project (criteria 4-5). GOAL.md signed off by the user 2026-12-08.
- Review branch feature/tier3-metrics, then tick GOAL criterion 3.
- A22 scheduler job: deferred by the user ("pick up later"). The exact schtasks line (05:35 local = 00:05
  UTC at UTC+05:30) is in the docstring of scripts/budget_restart.py.
- Close the leftover test tab claude-code-setup-75 by hand (bridge close said no window; see Not done).

## Done (branch feature/tier3-metrics, pushed)
- Review of the whole tier 3 diff (inline; the reviewer agent type is not installed in this session). Findings
  3 raised / 3 confirmed / 3 fixed (49ac309): share_file overwrote same-named files within a minute (two
  Attachment lines, one file); share_file missed .git-credentials and .pgpass; session_metrics crashed on
  invalid UTF-8 in a transcript. Each has a test that fails on the old code.
- A22: scripts/budget_restart.py + test_budget_restart.py (9 checks: stop files in root and notes folder,
  recent session or subagent transcript, --quiet-min, case-insensitive folder, no bridge exit 2, missing root).
  Scheduler job NOT registered. Dry run on this repo correctly skipped (this session active).
- GOAL.md: criterion 1 now covers 6 self-tests; A22 question updated. README scripts row.
- Decisions (autonomous): review inline, not via an agent (small diff, no reviewer type available); A22 keeps
  the prompt-in-input-box limit visible rather than a workaround; criterion 3 check passes (A1-A18, A21, A22
  present) but stays unticked per its milestone ("after the user reviews the branch").

- A22 auto-start (user asked): budget_restart now opens the tab with no prompt, waits (wait-new), then a
  headless `claude -p --model haiku --allowedTools ListAgents,SendMessage -- <prompt>` messages the one new
  idle peer (state-file name or folder prefix); checks it went busy. Exit 4 = opened, not started; retry with
  --deliver-pid. Live run in this window: SENT claude-code-setup-75, session went busy. 15 checks.

## Not done / open
- handoff_tab close right after the live test: "no bridge window for this root" though open worked 1 min
  earlier. Unexplained; check the bridge heartbeat next session.
- heavy_lock on POSIX (flock) still untested: no POSIX machine here.

## In flight
- Nothing.

## Next (user, typed 2026-12-08: "check the rebuild brief and finish the build", parts B, C, D, E)
Brief: docs/rebuild-brief.md (identical to the untracked "Rebuild Brief.markdown" in the root; leave that file).
1. Part B: audit all 40 rules (B1-B4) against templates/, skills/, agents/, hooks/. Table in
   docs/brief-audit.md: rule | where encoded | gap. Fix the gaps (one commit per area).
2. Part C: same audit for the 12 platform facts against the scripts, bridge and skills.
3. Part D = A19 (now in scope; the user asked): workspace repo template (WORKSPACE.md, RESUME_LOG.md),
   workspace-resume and orchestrate skills, status script + tests. Then A20 away mode (Tier 4): build it with a
   dry-run; mail credentials go under Needs user.
4. Part E: E3 two-window test (open from the wrong window, tab lands in the right one) is not recorded:
   verify it live. Check that E4's baseline exists in EXPERIMENTS.md.
5. GOAL.md: drop A19/A20 from Not in scope; criterion 3 to cover parts A-E. Log as a user-asked change.
Hand off at the 120k guard as usual; criteria 4-5 still wait on the project choice.

## Checks: 6 self-tests ALL PASS; install.sh --dry-run exit 0. Commits 49ac309 + this one.

## Metrics
Cost: 331k input-eq (~$1.19 list); peak context 88k; spend above 150k 0
Agents: none; errors: cwd drift 1, nonzero exit 1
Typed messages 0; peer messages out 1; cache idle rewrites 0
review findings 3/3/3 | checks 6/0 | guard warnings 0
Goal progress: 2/6; criterion 3 passes its check, awaits your review; next: criteria 4-5 (needs project)

## Rules learnt this sprint
- `claude -p --allowedTools A B "prompt"` eats the prompt as a tool: use `--` before the prompt.
- Bash heredocs and `python -c` mangle `\n` inside Python string literals here; use Edit for such edits.

## Peers
- None. Chain 3 ends here (stop: next task needs the user).
