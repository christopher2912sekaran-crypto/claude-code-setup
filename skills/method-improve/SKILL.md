---
name: method-improve
description: Propose, start, review and judge changes to the Claude Code working method as measured experiments in the method repo's EXPERIMENTS.md, using scripts/session_metrics.py. Use at the every-5th-sprint method review, when the user accepts a method proposal, or when a running experiment is due for review.
---

# Method improve

Method repo: `{{CCO_PATH}}`. Ledger: `{{CCO_PATH}}/EXPERIMENTS.md` (entry format at its top). Metrics:
`"{{PYTHON_PATH}}" "{{CCO_PATH}}/scripts/session_metrics.py"` (`--all`, `--since <date>`, `--project <dir>`,
`--json`, `--anatomy`).

## Propose (method review, every 5th sprint)

1. Run the metrics with `--since` the last review date. Look for the biggest cost: spend above 150k, idle
   cache rewrites, start-up context (`--anatomy`), big Read/Bash results, agent start context, error kinds.
2. Write at most 3 proposals in the lead note, each as `change / metric / expected move`, with the numbers
   that motivated it. Proposals only: the user decides.

## Start (after the user accepts)

1. Check the limits: at most 3 entries `Status: running`, and none already on the same metric. If full, the
   proposal waits as `proposed`.
2. Retake the baseline with the exact command you will judge by, and paste the numbers.
3. Make the change in the method repo; list every file touched under Change, so it can be undone.
4. Add the entry under Running with `Status: running`, Started, and Review (at least 5 sessions of the kind).
5. Commit on the working branch; never on main.

## Review (when due)

1. Rerun the same command with `--since <Started>`. Fewer than 5 sessions of the kind: not due yet, leave it.
2. **Kept** only if the expected move happened and the guard metric did not get worse. Otherwise revert the
   files under Change; a revert is a result too.
3. Fill Result with the numbers and the verdict, move the entry under Done, and add a dated line to
   `learnings/` saying what was learnt.

## Rules in the method

Every rule names the metric it serves (or the incident in `learnings/` behind it). A rule with neither is a
candidate to drop at the next review.

In autonomous mode, starting or reverting an experiment still needs the user's acceptance: put it under
Needs user first and go on.
