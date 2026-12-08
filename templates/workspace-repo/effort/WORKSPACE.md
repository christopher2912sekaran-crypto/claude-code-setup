# Effort: {{EFFORT_NAME}}

Status: draft
Freeze: none
<!-- Status: draft / signed off <date> / paused / done. Freeze: none, or what must not change and until when.
     Keep this file under ~7 KB: history goes to RESUME_LOG.md. Only the resume and orchestrate sessions edit it. -->

## Members
| Folder | Remote | Branch | Role | Lead notes | Mode |
|---|---|---|---|---|---|
<!-- Folder: absolute, or relative to this file. Lead notes: folder in that repo, usually docs/handoffs.
     Mode: chain | interactive | paused | done. -->

## Contracts
| Contract | Owner | Doc | Users |
|---|---|---|---|

## Effort rules
- One review per feature on the whole diff; severity gate: fix high, medium only if it blocks the flow, lows batched.
- No routine test runs; one full suite at a time per machine (heavy_lock.py).
- Peers are told only what they must act on; no ack-only replies.
- Each member ends at the 120k guard with its lead note and hands off within its own repo.
- Members never block on a peer: build against the contract or a fake.
- Each lead note ends with `Board item #n: done|doing|blocked` for the rows it worked on.

## Board
| # | Item | Owner | Needs | Status | Live session |
|---|---|---|---|---|---|
<!-- Item: at most 2 lines. Owner: a member folder name. Needs: "-", board ids ("#2, #3"), or a member/user.
     Status: todo | doing | blocked | done. A member with no next task takes its lowest todo row whose
     Needs is "-" or only done rows. Ideas go in members' lead notes, not here. -->

## Needs user
<!-- Numbered; numbers are never reused. The user types "drop 4" -> "4. (dropped <date>) ...";
     "seen" for a decision review -> "(seen <date>)". -->
