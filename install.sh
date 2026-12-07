#!/usr/bin/env bash
# Install the method on this machine (Git Bash on Windows, or any bash).
#   1. finds a real Python 3 (not the Windows Store stub),
#   2. runs the hook self-tests,
#   3. copies the shared skills to ~/.claude/skills/<name>/ with {{CCO_PATH}}
#      and {{PYTHON_PATH}} filled in (written to .new, then moved into place),
#   4. registers the hooks in ~/.claude/settings.json
#      (backup first; safe to rerun).
# Options:
#   --all              also install the per-project skills and the agents at
#                      user level. Caveat: a user-level skill is found first and
#                      shadows a project's adapted copy of the same name.
#   --python P         use this interpreter
#   --dry-run          show what would change, write nothing
# Later: builds and installs the VS Code handoff bridge (Tier 2, A10).
set -euo pipefail

SHARED_SKILLS="project-setup"
PROJECT_SKILLS="handoff spec-keeper feature-review design-review session-end"

DRY=""
ALL=""
PY=""
while [ $# -gt 0 ]; do
  case "$1" in
    --dry-run) DRY="--dry-run" ;;
    --all) ALL=1 ;;
    --python) shift; PY="$1" ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

cd "$(dirname "$0")"
if command -v cygpath >/dev/null 2>&1; then CCO="$(cygpath -m "$(pwd)")"; else CCO="$(pwd)"; fi

if [ -z "$PY" ]; then
  for c in python3 python py; do
    if command -v "$c" >/dev/null 2>&1; then
      exe="$("$c" -c 'import sys; print(sys.executable if sys.version_info >= (3, 8) else "")' 2>/dev/null || true)"
      case "$exe" in
        ""|*WindowsApps*) ;;
        *) PY="$exe"; break ;;
      esac
    fi
  done
fi
[ -n "$PY" ] || { echo "No Python 3.8+ found; pass --python <path>" >&2; exit 1; }
PY="${PY//\\//}"
echo "method repo: $CCO"
echo "python:      $PY"

"$PY" scripts/test_hooks.py >/dev/null || { echo "hook self-test FAILED: run $PY scripts/test_hooks.py" >&2; exit 1; }
echo "hook self-test: PASS"

if [ -n "$ALL" ]; then
  echo "--all: user-level copies shadow projects' adapted skills of the same name"
  "$PY" scripts/install_skills.py --cco "$CCO" --python "$PY" --agents $DRY $SHARED_SKILLS $PROJECT_SKILLS
else
  "$PY" scripts/install_skills.py --cco "$CCO" --python "$PY" $DRY $SHARED_SKILLS
fi

"$PY" scripts/install_settings.py --python "$PY" --cco "$CCO" $DRY
echo "done. Restart Claude Code (or reload the VS Code window) to load the hooks."
