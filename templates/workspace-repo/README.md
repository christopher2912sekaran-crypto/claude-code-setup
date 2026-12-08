# Workspace repo

One git repo for multi-repo efforts (brief A19, part D). It holds one folder per effort, each with:

- `WORKSPACE.md`: Status, Freeze, Members, Contracts, Effort rules, Board, Needs user. Kept small.
- `RESUME_LOG.md`: append-only history.

Create an effort: `python <method repo>/scripts/workspace_status.py new <this repo> <effort-name>`.
Then use the `orchestrate` skill in a session opened on this repo. Member repos keep their own code, docs and
lead notes; nothing from them is copied here.
