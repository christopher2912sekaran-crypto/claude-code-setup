# Experiments

Method changes being tried, one entry each. Proposals come from the every-5th-sprint method review in
`session-end`; the user accepts them; the `method-improve` skill runs and judges them.

Rules: at most 3 running at once; no two share a metric; judge only after at least 5 sessions of the kind.
Kept means the expected move happened and the guard metric did not get worse. Anything else is reverted, and
that is a result too. Every rule in the method names its metric; a rule with no metric and no incident behind
it gets dropped.

## Baseline

Command: `python scripts/session_metrics.py --all` (taken 2026-12-08, prices as of 2026-11-03, list $; the bill
is ~1.25x). Two finished lead sessions, no agents yet; too few to judge anything by, kept as the starting point.

| Session | Cost input-eq | List $ | Peak ctx | Spend >150k | Errors | Typed | Peer out | Idle rewrites |
|---|---|---|---|---|---|---|---|---|
| 6e98681b rebuild brief (Sprint 1) | 1172k | 4.24 | 135k | 0 | nonzero exit 1, cwd drift 1, permission denied 1 | 7 | 1 | 0 |
| 00a5b356 Sprint 2 handoff bridge | 866k | 2.94 | 162k | 201k | cwd drift 3, nonzero exit 1 | 4 | 2 | 0 |

Retake with `--since <date>` before starting an experiment, and paste the numbers into its Baseline.

## Entry format

```
### E<n>. <short name>
Status: proposed | running | kept | reverted
Change: <exact files and what changed, so it can be undone>
Metric: <session_metrics.py line or field> ; guard: <metric that must not get worse>
Baseline: <command> -> <numbers>
Expected: <metric> from <x> to <y>
Started: <date>, sprint <n>
Review: after <n> sessions of kind <lead|agent>
Result: <numbers, kept or reverted, date>
```

## Running

None.

## Done

None yet.
