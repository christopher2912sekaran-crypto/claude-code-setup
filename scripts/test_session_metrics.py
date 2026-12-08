#!/usr/bin/env python3
"""Self-test for scripts/session_metrics.py.

Builds fake transcripts in a temp ~/.claude (CC_CLAUDE_HOME) and checks the traps:
one message id over several lines counts once with max usage, images ~1.5k, idle
cache rewrite after a TTL gap, error kinds, typed vs peer messages, subagent folder
with type from meta.json or record, --block and --json output.
Prints PASS/FAIL per check; exit 1 on any FAIL.
Usage: python scripts/test_session_metrics.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SM = os.path.join(ROOT, "scripts", "session_metrics.py")
FAILS = []
SID = "11111111-2222-3333-4444-555555555555"
MODEL = "claude-opus-5-5"


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + str(detail)))
    if not cond:
        FAILS.append(name)


def t(sec):
    return "2026-12-08T10:%02d:%02dZ" % (sec // 60, sec % 60) if sec < 3600 else \
        "2026-12-08T%02d:%02d:%02dZ" % (10 + sec // 3600, (sec % 3600) // 60, sec % 60)


def asst(mid, sec, inp=0, cw=0, cr=0, out=0, cw1h=0, content=None, model=MODEL):
    return {"type": "assistant", "timestamp": t(sec), "message": {
        "id": mid, "model": model, "content": content or [],
        "usage": {"input_tokens": inp, "cache_creation_input_tokens": cw, "cache_read_input_tokens": cr,
                  "output_tokens": out, "cache_creation": {"ephemeral_1h_input_tokens": cw1h}}}}


def result(sec, tid, content, is_error=False, denial=None):
    o = {"type": "user", "timestamp": t(sec), "message": {"content": [
        {"type": "tool_result", "tool_use_id": tid, "content": content, "is_error": is_error}]}}
    if denial:
        o["toolDenialKind"] = denial
    return o


def tool_use(tid, name, inp=None):
    return {"type": "tool_use", "id": tid, "name": name, "input": inp or {}}


def write(path, records):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")
        f.write("not json\n")   # a broken line must be skipped
    with open(path, "ab") as f:
        f.write(b"\xff\xfe not utf-8\n")   # and so must invalid UTF-8


def build(home):
    proj = os.path.join(home, "projects", "C--fake-proj")
    lead = [
        {"type": "custom-title", "customTitle": "Fake sprint"},
        {"type": "attachment", "timestamp": t(0), "attachment": {"type": "skill_listing", "x": "a" * 400}},
        {"type": "user", "timestamp": t(1), "origin": {"kind": "human"}, "message": {"content": "hi"}},
        {"type": "user", "timestamp": t(2), "origin": {"kind": "peer"}, "message": {"content": "peer says"}},
        # msg A spans 2 lines: usage max per field, counted once.
        asst("A", 3, inp=10, cw=20000, cr=0, out=50, cw1h=20000, content=[tool_use("t1", "Read")]),
        asst("A", 3, inp=10, cw=20000, cr=0, out=100, cw1h=20000,
             content=[tool_use("t2", "Agent", {"subagent_type": "Explore"})]),
        result(4, "t1", [{"type": "image", "source": {"data": "x" * 400000}}, {"type": "text", "text": "a" * 400}]),
        result(5, "t2", "Exit code 2\nboom", is_error=True),
        # msg B after a 2h gap (> 1h lead TTL), big cache write: one idle rewrite.
        asst("B", 7205, inp=5, cw=160000, cr=0, out=10,
             content=[tool_use("t3", "SendMessage", {"to": "x", "message": "hello"}), tool_use("t4", "Bash")]),
        result(7206, "t3", "ok"),
        result(7207, "t4", "Permission for this action was denied", is_error=True, denial="classifier"),
        {"type": "assistant", "timestamp": t(7208), "isApiErrorMessage": True,
         "message": {"model": "<synthetic>", "content": []}},
    ]
    write(os.path.join(proj, SID + ".jsonl"), lead)
    sub = os.path.join(proj, SID, "subagents")
    write(os.path.join(sub, "agent-a1.jsonl"), [asst("S1", 10, inp=1000, out=10, content=[tool_use("s", "Bash")]),
                                                result(11, "s", "fork: Resource temporarily unavailable", True)])
    with open(os.path.join(sub, "agent-a1.meta.json"), "w") as f:
        json.dump({"agentType": "Explore"}, f)
    write(os.path.join(sub, "agent-a2.jsonl"), [dict(asst("S2", 12, inp=2000), agentType="Plan")])
    write(os.path.join(sub, "agent-a3.jsonl"), [asst("S3", 13, inp=500)])
    write(os.path.join(sub, "agent-empty.jsonl"), [])
    return proj


def run(home, *args, sid=None):
    e = dict(os.environ, CC_CLAUDE_HOME=home)
    e.pop("CLAUDE_CODE_SESSION_ID", None)
    if sid:
        e["CLAUDE_CODE_SESSION_ID"] = sid
    p = subprocess.run([sys.executable, "-I", SM] + list(args), capture_output=True, env=e, timeout=60)
    return p.returncode, p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace")


def main():
    home = tempfile.mkdtemp(prefix="sm-test-")
    try:
        build(home)
        rc, out, err = run(home, "--all", "--json", "--anatomy")
        check("json runs", rc == 0, err)
        rows = json.loads(out)
        s = rows[0] if isinstance(rows, list) else rows
        # lead: A = 10 + 1.25*20000 + 5*100 = 25510; B = 5 + 1.25*160000 + 50 = 200055
        lead = 10 + 1.25 * 20000 + 5 * 100 + 5 + 1.25 * 160000 + 5 * 10
        check("message id counted once, max usage", s["lead_cost_ie"] == round(lead), s["lead_cost_ie"])
        check("peak context", s["peak_ctx"] == 160005, s["peak_ctx"])
        check("spend above 150k", s["spend_above_150k_ie"] == 200055, s["spend_above_150k_ie"])
        check("idle rewrite after TTL gap", s["cache_idle_rewrites"] == 1, s["cache_idle_rewrites"])
        check("typed vs peer", s["typed_messages"] == 1, s["typed_messages"])
        check("peer messages out", s["peer_messages_out"] == 1, s["peer_messages_out"])
        check("spawns by subagent_type", s["agents_spawned"] == {"Explore": 1}, s["agents_spawned"])
        e = s["errors"]
        check("error: nonzero exit", e.get("nonzero exit") == 1, e)
        check("error: permission denied", e.get("permission denied") == 1, e)
        check("error: API synthetic", e.get("API") == 1, e)
        check("error: shell fork from subagent", e.get("shell fork") == 1, e)
        ag = s["agents"]
        check("agent type from meta.json", ag.get("Explore", {}).get("count") == 1, ag)
        check("agent type from record", ag.get("Plan", {}).get("count") == 1, ag)
        check("agent type unknown", ag.get("unknown", {}).get("count") == 1, ag)
        check("empty agent skipped", sum(v["count"] for v in ag.values()) == 3, ag)
        check("total includes agents", s["cost_ie"] == round(lead) + 1050 + 2000 + 500, s["cost_ie"])
        # dollars: opus-5-5 (4, 20, 5, 8, 0.2) per M
        d = (15 * 4 +110 * 20 + 20000 * 8 + 160000 * 5) / 1e6 + (3500 * 4 + 10 * 20) / 1e6
        check("list dollars", abs(s["dollars"] - round(d, 2)) < 0.006, (s["dollars"], d))
        tt = s["_anatomy"]["tool_tokens"]
        check("image counted ~1.5k", tt.get("Read") == 1500 + 100, tt)
        check("title from custom-title", s["title"] == "Fake sprint", s["title"])
        check("startup attachment counted", any(k.startswith("attachment:skill_listing")
                                                for k in s["_anatomy"]["startup"]), s["_anatomy"]["startup"])

        rc, out, err = run(home, "--block", sid=SID)
        lines = out.strip().splitlines()
        check("block: 3 lines", rc == 0 and len(lines) == 3, out + err)
        check("block: cost line", lines and lines[0].startswith("Cost: ") and "peak context 160k" in lines[0], out)
        rc, out, err = run(home, "--block")
        check("block without session id fails", rc != 0, out)

        rc, out, err = run(home, "--all", "--anonymise", "--json")
        check("anonymise hides ids", SID not in out and "fake-proj" not in out and "Fake sprint" not in out, out[:200])
        rc, out, err = run(home, "--all", "--since", "2027-01-01")
        check("since filters", rc == 1 and "no sessions" in out, out)
        rc, out, err = run(home, "--all", "--anatomy")
        check("text mode runs", rc == 0 and "start-up:" in out and "tool results:" in out, out + err)
    finally:
        shutil.rmtree(home, ignore_errors=True)
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
