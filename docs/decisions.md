# Decisions (method repo)

## D-1 (2026-12-08) GOAL scope widened to brief parts A-E (user-asked)
Decision: A19 and A20 are in scope; criterion 3 covers parts A-E. Asked by the user ("finish the build", parts B-E).
Why: the user's request, recorded in lead note 5.

## D-2 (2026-12-08) Away-mode folder is ~/.claude/away_mail (autonomous)
Decision: queue folder `away_mail`, flag file `AWAY`. Rejected: `~/.claude/away` (same name as the flag on Windows).
Why: the test hit it: Windows names ignore case.

## D-3 (2026-12-08) Away hook only queues; sending is a separate opt-in script (autonomous)
Decision: away_notify.py writes outbox JSON; away_mail.py sends only with --send. The hook is registered only with
install.sh --away. Rejected: sending from the hook (slow, an external send on every Stop).
Why: hooks must be fast and never send on their own; real mail needs the user's settings.

## D-4 (2026-12-08) Workspace format parsed by a script (autonomous)
Decision: WORKSPACE.md sections and tables are fixed (templates/workspace-repo) so workspace_status.py can give
the digest, the next board row and a format check. Board rows are edited only by resume/orchestrate sessions.
Why: part D "check each member from files and git, never from messages".
