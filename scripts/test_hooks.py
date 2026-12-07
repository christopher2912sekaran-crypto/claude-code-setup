#!/usr/bin/env python3
"""Self-test for hooks/context_guard.py and hooks/session_title.py.

Builds fake transcripts in a temp folder, feeds the hooks synthetic payloads
and checks their output. Prints PASS/FAIL per check; exit 1 on any FAIL.
Usage: python scripts/test_hooks.py
"""
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GUARD = os.path.join(ROOT, "hooks", "context_guard.py")
TITLE = os.path.join(ROOT, "hooks", "session_title.py")
FAILS = []


def run(script, payload, env=None):
    e = dict(os.environ)
    e.update(env or {})
    p = subprocess.run([sys.executable, "-I", "-S", script],
                       input=json.dumps(payload).encode(), capture_output=True,
                       env=e, timeout=30)
    out = p.stdout.decode().strip()
    return p.returncode, (json.loads(out) if out else None)


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


def assistant(tokens, sidechain=False):
    return json.dumps({"type": "assistant", "isSidechain": sidechain,
                       "message": {"usage": {
                           "input_tokens": 10,
                           "cache_creation_input_tokens": 0,
                           "cache_read_input_tokens": tokens - 10}}})


def write(path, lines):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def test_guard(tmp):
    t = os.path.join(tmp, "sess1.jsonl")
    ev = {"hook_event_name": "PostToolUse", "transcript_path": t}

    write(t, [assistant(50000)])
    rc, out = run(GUARD, ev)
    check("guard: quiet below soft", rc == 0 and out is None)

    write(t, [assistant(50000), assistant(130000)])
    rc, out = run(GUARD, ev)
    ctx = out and out["hookSpecificOutput"]["additionalContext"]
    check("guard: soft fires", bool(ctx) and "soft" in ctx)
    check("guard: event name echoed",
          out and out["hookSpecificOutput"]["hookEventName"] == "PostToolUse")
    rc, out = run(GUARD, ev)
    check("guard: soft only once", out is None)

    write(t, [assistant(190000), assistant(5, sidechain=True)])
    rc, out = run(GUARD, dict(ev, hook_event_name="UserPromptSubmit"))
    ctx = out and out["hookSpecificOutput"]["additionalContext"]
    check("guard: hard fires, sidechain ignored", bool(ctx) and "hard" in ctx)

    write(t, [assistant(40000)])
    run(GUARD, ev)
    write(t, [assistant(125000)])
    rc, out = run(GUARD, ev)
    check("guard: re-arms after compaction", out is not None)

    sub = os.path.join(tmp, "sess1", "subagents", "agent-abc.jsonl")
    write(sub, [assistant(150000, sidechain=True)])
    rc, out = run(GUARD, dict(ev, agent_id="abc", transcript_path=os.path.join(tmp, "sess2.jsonl")))
    check("guard: missing subagent file is quiet", out is None)
    rc, out = run(GUARD, dict(ev, agent_id="abc"))
    check("guard: subagent transcript measured", out is not None)

    t3 = os.path.join(tmp, "sess3.jsonl")
    write(t3, [assistant(60000)])
    rc, out = run(GUARD, dict(ev, transcript_path=t3), {"CC_GUARD_SOFT": "50k"})
    check("guard: CC_GUARD_SOFT override", out is not None)
    write(t3, [assistant(200000)])
    rc, out = run(GUARD, dict(ev, transcript_path=t3), {"CC_GUARD_OFF": "1"})
    check("guard: CC_GUARD_OFF", out is None)

    rc, out = run(GUARD, {"transcript_path": os.path.join(tmp, "nope.jsonl")})
    check("guard: missing transcript exits 0", rc == 0 and out is None)
    p = subprocess.run([sys.executable, "-I", "-S", GUARD], input=b"{bad",
                       capture_output=True)
    check("guard: bad json exits 0", p.returncode == 0 and not p.stdout)


def test_title(tmp):
    repo = os.path.join(tmp, "repo")
    os.makedirs(os.path.join(repo, ".git"))
    os.makedirs(os.path.join(repo, "docs"))
    sub = os.path.join(repo, "app", "src")
    os.makedirs(sub)
    handoff = os.path.join(repo, "docs", "HANDOFF.md")
    with open(handoff, "w", encoding="utf-8", newline="") as f:
        f.write("# Handoff\r\n\r\n## Gotchas\r\n\r\n- x\r\n\r\n## Live session\r\n\r\nLive session: old (2026-01-01 00:00)\r\n")
    t = os.path.join(tmp, "title.jsonl")
    write(t, [assistant(100)])

    ev = {"hook_event_name": "UserPromptSubmit", "session_id": "s1",
          "transcript_path": t, "cwd": sub,
          "prompt": "Title: Sprint 4 - auth\nPlease continue."}
    rc, out = run(TITLE, ev)
    check("title: sessionTitle printed",
          out and out["hookSpecificOutput"]["sessionTitle"] == "Sprint 4 - auth")
    with open(t, encoding="utf-8") as f:
        n1 = f.read().count('"custom-title"')
    check("title: custom-title appended", n1 == 1)
    run(TITLE, ev)
    with open(t, encoding="utf-8") as f:
        n2 = f.read().count('"custom-title"')
    check("title: not re-appended when unchanged", n2 == 1)
    with open(handoff, encoding="utf-8", newline="") as f:
        h = f.read()
    check("title: HANDOFF live line updated",
          "Live session: Sprint 4 - auth (" in h and "old (" not in h)
    check("title: CRLF kept", "\r\n" in h and "\n" not in h.replace("\r\n", ""))

    rc, out = run(TITLE, dict(ev, prompt="x" * 2100 + "\nTitle: late"))
    check("title: ignored past 2000 chars", out is None)
    wrapped = ('<cross-session-message from="lead" ' + "a" * 2100 +
               '>\nTitle: From peer\nbody</cross-session-message>')
    rc, out = run(TITLE, dict(ev, prompt=wrapped))
    check("title: found past wrapper",
          out and out["hookSpecificOutput"]["sessionTitle"] == "From peer")
    rc, out = run(TITLE, dict(ev, prompt="no title here"))
    check("title: quiet without Title line", out is None)

    outside = os.path.join(tmp, "outside")
    os.makedirs(os.path.join(outside, "docs"))
    open(os.path.join(outside, "docs", "HANDOFF.md"), "w").close()
    inner = os.path.join(outside, "proj")
    os.makedirs(os.path.join(inner, ".git"))
    run(TITLE, dict(ev, cwd=inner, prompt="Title: nope"))
    check("title: never past git top",
          os.path.getsize(os.path.join(outside, "docs", "HANDOFF.md")) == 0)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        test_guard(tmp)
        test_title(tmp)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    sys.exit(1 if FAILS else 0)
