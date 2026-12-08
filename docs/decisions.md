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

## D-5 (2026-12-08) Own notices are tagged, not matched by sender (autonomous)
Decision: away_mail.py sets `X-Claude-Away: <code>` on every notice and skips tagged mail when looking for replies.
Rejected: skipping mail from AWAY_MAIL_FROM (a user mailing themself replies from that same address).
Why: review found a self-addressed notice would be read as its own reply.

## D-6 (2026-12-08) E3 live test leaves the test tab open (autonomous)
Decision: open the test tab in the other window with no prompt and do not close it automatically.
Rejected: `handoff_tab.py close` by title (the other window already has a tab with the same default title).
Why: closing by title could close the user's own tab in another project.
