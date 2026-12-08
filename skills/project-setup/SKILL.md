---
name: project-setup
description: Set up the Claude Code working method in a project, or update a project to the method's latest files. Copies the CLAUDE.md template (merging, never overwriting), the docs skeleton, the per-project skills and agents, and records what was copied. Use when the user asks to set up, onboard or update a project with the method.
---

# Project setup

Method repo: `{{CCO_PATH}}`. Python: `{{PYTHON_PATH}}`.

## 1. Sync
From anywhere, run:

```
"{{PYTHON_PATH}}" "{{CCO_PATH}}/scripts/project_sync.py" "<project root>"
```

The same command does a first setup and an update. It:
- copies missing files: `CLAUDE.md`, `docs/` skeleton (HANDOFF, GOAL, inventory, decisions, design-guide, handoffs/archive), `workspace/`, `.claude/skills/{handoff,spec-keeper,feature-review,design-review,session-end,goal-setting}`, `.claude/agents/*.md`;
- replaces a file only when its sha1 still matches what was last copied (the project never changed it);
- never overwrites a file the project changed or already had: it prints a diff and puts the new template in `.claude/cco-incoming/`;
- rewrites `.claude/cco-copies.txt` (`<sha1> <path>` per copied file);
- lists the placeholders (`{{...}}`) left.

## 2. Merge what it could not copy
For each `MERGE NEEDED` file (always `CLAUDE.md` if the project had one):
- Read the project's file and the template in `.claude/cco-incoming/<path>`.
- Merge: keep everything project-specific; add the template's missing sections and rules; where both have a section, keep the project's facts and the template's structure. For `CLAUDE.md`, keep existing commands and safety rules.
- Show the user the merged result as a diff before writing it.
- Then run the command the script printed with `--mark-merged <paths>`, and delete `.claude/cco-incoming/` when it is empty.

## 3. Placeholders
List the placeholders left, grouped by file. Fill the ones you can find from the project (name, branch, start/test commands, python path from its venv) and ask the user for the rest. Never invent commands: run or find them.

## 4. Settings (show, never edit)
Hooks are registered once at user level (the method's install.sh) and must not be added to the project: a hook registered twice runs twice. Show the user this optional project `.claude/settings.json` snippet to add themselves, adjusted to the project's real commands:

```json
{
  "permissions": {
    "allow": [
      "Bash(git status:*)",
      "Bash(git diff:*)",
      "Bash(git log:*)",
      "Bash(<test command>:*)"
    ],
    "deny": [
      "Read(./.env)",
      "Read(./.env.*)"
    ]
  }
}
```

Do not edit any settings file yourself.

## 5. Report
At most 10 lines: files added / updated / merged, placeholders still open, and what the user needs to do (settings, any unanswered placeholders).
