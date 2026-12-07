Title: Sprint 2 - Tier 2 handoff bridge
# Sprint 1 lead note (2026-12-08)

## Needs user first
- None blocking. `main` has no commits on GitHub, so no PR can target it yet; ask before creating one on main.

## Done
- Tier 1 (A1-A9) built on branch `feature/tier1-core`, pushed (7ee2d32). See README.md for the layout.
- Installed on this machine: hooks registered in ~/.claude/settings.json; project-setup skill in ~/.claude/skills/.
- The user added permissions themselves: allow SendMessage and `git push [-u] origin feature/*`; deny force pushes.
- The brief is in the repo: docs/rebuild-brief.md (Part A line 10, Tier 2 line 114, Tier 3 line 176, Part B line 225, Part C line 329, Part E line 383). Grep it; don't read it whole.

## In flight
- Nothing.

## Next (in order; one tier per session, hand off at the 120k guard)
1. Sprint 2: A10-A14 (brief lines 114-175, platform facts Part C). Bridge extension in `bridge/` (~100 lines JS,
   package.json, built and installed by install.sh: copy to ~/.vscode/extensions/<publisher>.handoff-bridge-<ver>/);
   `scripts/handoff_tab.py` (open/close/close-self/windows/wait-new, exit 2 = no bridge);
   `scripts/open_tab.ps1` fallback; `skills/session-handoff/SKILL.md` (shared, installed by install.sh).
   Unit-test handoff_tab.py with a fake bridge folder (like scripts/test_hooks.py). A14 is a note in README only.
2. Sprint 3: A15-A17 (metrics script, goal-setting skill + GOAL.md template per A16, method-improve skill + EXPERIMENTS.md format per A17). Take a first baseline.
3. Sprint 4: A21 heavy_lock.py, A18 session-attachments. Skip A19, A20, A22 unless the user asks.

## Owed checks
- Two-window bridge test (Part E.3): open from the wrong window, check the tab lands in the right one. Needs the user's VS Code; the user must reload after install.

## Checks
- scripts/test_hooks.py: 21 PASS. scripts/staged_check.py: PASS. Commit 7ee2d32.

## Metrics
- Agents spawned 0 (all inline). Lead context at end ~140k. Guard warnings: soft 1 (fired live at ~125k).

## Rules learnt this sprint
- Sessions can't write permissions into settings (refused as Undermining Oversight): document them for the user.
- staged_check flags its own pattern lines: they carry `# staged-check: ok`.

## Peers
- None. Work in this repo only, on a new branch `feature/tier2-bridge` from `feature/tier1-core`.
