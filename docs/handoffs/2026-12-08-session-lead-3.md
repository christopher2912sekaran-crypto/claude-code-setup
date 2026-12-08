# Sprint 3 lead note, part 1 (2026-12-08)

## Needs user first
- None.

## Done
- Branch `feature/tier3-metrics` (from `feature/tier2-bridge`), pushed.
- A15 `scripts/session_metrics.py` (stdlib): cost in input-eq, list $ by model (PRICES dated 2026-11-03, from the
  claude-api skill's model table; 1h cache write = 2x input, 5m = 1.25x), peak context, spend above 150k, agents by
  type (subagents/agent-*.jsonl; type from agent-*.meta.json `agentType` or a record field, else "unknown"; spawn
  counts by subagent_type from the lead's Agent/Task calls), errors by kind, typed messages (`origin.kind == human`),
  cache idle rewrites, peer messages out. Flags: --block --all --project --since --anatomy --json --anonymise.
  Run on this repo's 2 real sessions: plausible numbers (see Metrics).
- Decision (autonomous): the user approved autonomous work in this repo (2026-12-08): keep going until the guard,
  then hand off via session-handoff. Saved in memory.

## In flight
- Nothing.

## Next
1. A15 leftovers: `scripts/test_session_metrics.py` with fake transcripts in a temp CC_CLAUDE_HOME (message id
   counted once with max usage, image ~1.5k, idle rewrite after TTL gap, error kinds, typed vs peer, subagent
   folder). Not yet checked: subagent type detection on a real agent transcript (none exist on this machine yet).
2. A16 goal-setting skill + update `templates/docs/GOAL.md` (brief line 191: outcome, 3-7 done criteria each with
   "checked by" + target, not in scope, constraints, questions, milestones; `Status: signed off <date>`; sessions
   read only "Done when" + Milestones; `Goal progress: <met>/<total>; <movement>; next: <milestone>`).
3. A17 method-improve skill + rewrite EXPERIMENTS.md to the entry format (brief line 197). Take a first baseline:
   `python scripts/session_metrics.py --all` into EXPERIMENTS.md's Baseline.
4. Wire `session_metrics.py --block` into the session-end skill's Metrics line.
5. Then Sprint 4: A21 heavy_lock.py, A18 session-attachments.

## Checks
- session_metrics.py on real transcripts (default, --anatomy, --block): runs, output plausible. No unit test yet.

## Metrics
- Sprint 2 session (00a5b356): 693k input-eq (~$2.51 list); peak 154k; spend above 150k 27k; agents none; errors
  cwd drift 3, nonzero exit 1; typed 4; peer out 1; idle rewrites 0.
- Guard: soft fired at ~153k. Cause: loading the claude-api skill for prices cost ~45k. Rule below.

## Rules learnt this sprint
- Don't load the claude-api skill just for a price table (~45k context); the PRICES table in session_metrics.py is
  the source now. Next time grep its model table or ask a searcher.

## Peers
- None. Handed off to a new tab via session-handoff (chain 2).
