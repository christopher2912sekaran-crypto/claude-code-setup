# Sprint 2 lead note (2026-12-08)

## Needs user first
- Reload every VS Code window: `bash install.sh` was run at the user's request (bridge 0.1.0 installed, skills
  and hooks updated); the bridge starts only after a reload.
- Two-window bridge test (Part E.3), owed since Sprint 1: with two windows open on different folders, from a session
  in window A run `python scripts/handoff_tab.py open "<A's root>"` while window B has focus; the tab must land in A.
  Also `close <root> <title>` on a test tab. Not doable from a session.

## Done
- Branch `feature/tier2-bridge` (from `feature/tier1-core`), pushed.
- A10 `bridge/extension.js` + `package.json` (plain JS, no build). Heartbeat 3 s, request poll 700 ms, claim by
  rename, 60 s expiry, open via `claude-vscode.primaryEditor.open`, close by label match with 8 s delay.
- A11 `scripts/handoff_tab.py`: open / close / close-self / windows / wait-new; exit 2 = no bridge. Heartbeats older
  than 10 s count as dead; it re-checks 3 times (a heartbeat is unreadable for a moment while being replaced on
  Windows).
- A12 `scripts/open_tab.ps1 -Folder <name>`: exit 1 no window, 3 focus did not take. Not run (it moves focus).
- A13 `skills/session-handoff/SKILL.md` (shared, installed by install.sh with paths filled in).
- A14: README note only. install.sh: bridge step (`--no-bridge` to skip) + handoff_tab self-test.

## In flight
- Nothing.

## Next
1. Sprint 3: A15-A17 (metrics script, goal-setting skill + GOAL.md template per A16, method-improve skill +
   EXPERIMENTS.md format per A17). Take a first baseline.
2. Sprint 4: A21 heavy_lock.py, A18 session-attachments. Skip A19, A20, A22 unless the user asks.

## Checks
- scripts/test_handoff_tab.py: ALL PASS, 5 of 5 runs (17 checks incl. JS label matching via node).
- install.sh --dry-run: PASS (runs both self-tests).

## Metrics
- Agents spawned 0 (one component per item; inline). Lead context at end ~60k.

## Rules learnt this sprint
- The user merges to `main` themselves: never merge or open a PR to main, and don't list it as Needs user.
- Windows: renaming over a file another process has open fails (EPERM). Heartbeat writers skip that beat; readers
  retry. Tests' fake writers must write atomically too.

## Peers
- None. The Sprint 1 lead session asked for this sprint (not autonomous mode) and was told "received".
