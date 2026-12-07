#!/usr/bin/env python3
"""Context guard hook (PostToolUse + UserPromptSubmit).

Reads the tail of the session transcript, takes the last assistant message's
usage (input + cache_creation + cache_read tokens) and, once per level, injects
a warning as additionalContext:

  soft (default 120k): finish this step, run the end routine, hand off.
  hard (default 180k): stop now and write the handoff note.

Subagents: when the payload carries agent_id, the subagent's own transcript
<transcript without .jsonl>/subagents/agent-<id>.jsonl is measured instead.

State lives in the temp folder, one file per transcript. A level re-arms when
the context drops below it again (e.g. after a compaction).

Env: CC_GUARD_SOFT, CC_GUARD_HARD (tokens, "120000" or "120k"), CC_GUARD_OFF=1.
Never blocks: always exits 0. Errors go to <temp>/cc_context_guard.log.
Standard library only; run as `python -I -S context_guard.py`.
"""
import hashlib
import json
import os
import sys
import tempfile
import time

TAIL_BYTES = 1024 * 1024
TMP = tempfile.gettempdir()
STATE_DIR = os.path.join(TMP, "cc_context_guard")
LOG_PATH = os.path.join(TMP, "cc_context_guard.log")

SOFT_MSG = (
    "CONTEXT GUARD (soft): this session is at ~{k}k tokens of context "
    "(soft limit {soft}k). Finish the current step only, then run the end "
    "routine (lead: session-end skill; agent: handoff skill), write the "
    "handoff and start nothing new."
)
HARD_MSG = (
    "CONTEXT GUARD (hard): this session is at ~{k}k tokens of context "
    "(hard limit {hard}k). Stop now. Write the handoff note immediately "
    "(done / in flight / next / not done) and do no further work."
)


def log(msg):
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


def env_tokens(name, default):
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    try:
        if raw.endswith("k"):
            return int(float(raw[:-1]) * 1000)
        return int(raw)
    except ValueError:
        log("bad %s=%r, using %d" % (name, raw, default))
        return default


def transcript_for(payload):
    """Return (path, is_subagent). Path may not exist."""
    path = payload.get("transcript_path") or ""
    agent_id = payload.get("agent_id")
    if path and agent_id:
        base = path[:-6] if path.endswith(".jsonl") else path
        return os.path.join(base, "subagents", "agent-%s.jsonl" % agent_id), True
    return path, False


def last_context_tokens(path, is_subagent):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        partial = size > TAIL_BYTES
        if partial:
            f.seek(size - TAIL_BYTES)
        data = f.read()
    lines = data.split(b"\n")
    if partial:
        lines = lines[1:]  # first line is probably cut
    for raw in reversed(lines):
        if b'"usage"' not in raw:
            continue
        try:
            obj = json.loads(raw)
        except ValueError:
            continue
        if obj.get("type") != "assistant":
            continue
        if obj.get("isSidechain") and not is_subagent:
            continue  # old-style subagent lines inside the lead transcript
        usage = (obj.get("message") or {}).get("usage") or {}
        total = 0
        for key in ("input_tokens", "cache_creation_input_tokens",
                    "cache_read_input_tokens"):
            try:
                total += int(usage.get(key) or 0)
            except (TypeError, ValueError):
                pass
        if total > 0:  # skip synthetic messages with zero usage
            return total
    return None


def state_path(transcript):
    key = hashlib.sha1(transcript.encode("utf-8", "replace")).hexdigest()[:20]
    return os.path.join(STATE_DIR, key + ".json")


def load_level(sp):
    try:
        with open(sp, encoding="utf-8") as f:
            return int(json.load(f).get("level", 0))
    except (OSError, ValueError, TypeError, AttributeError):
        return 0


def save_level(sp, level, tokens):
    os.makedirs(STATE_DIR, exist_ok=True)
    tmp = sp + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"level": level, "tokens": tokens, "at": int(time.time())}, f)
    os.replace(tmp, sp)


def main():
    if os.environ.get("CC_GUARD_OFF") == "1":
        return
    raw = sys.stdin.buffer.read().decode("utf-8", "replace")
    if not raw.strip():
        return
    payload = json.loads(raw)
    event = payload.get("hook_event_name") or "PostToolUse"
    transcript, is_sub = transcript_for(payload)
    if not transcript or not os.path.isfile(transcript):
        return
    tokens = last_context_tokens(transcript, is_sub)
    if tokens is None:
        return

    soft = env_tokens("CC_GUARD_SOFT", 120000)
    hard = env_tokens("CC_GUARD_HARD", 180000)
    level = 2 if tokens >= hard else 1 if tokens >= soft else 0

    sp = state_path(transcript)
    prev = load_level(sp)
    if level == prev:
        return
    save_level(sp, level, tokens)
    if level < prev:
        return  # context dropped (compaction): re-armed, nothing to say

    fmt = {"k": tokens // 1000, "soft": soft // 1000, "hard": hard // 1000}
    text = (HARD_MSG if level == 2 else SOFT_MSG).format(**fmt)
    out = {"hookSpecificOutput": {"hookEventName": event,
                                  "additionalContext": text}}
    sys.stdout.write(json.dumps(out))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # never block the session
        log("error: %r" % (exc,))
    sys.exit(0)
