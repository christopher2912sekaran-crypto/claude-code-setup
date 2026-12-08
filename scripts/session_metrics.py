#!/usr/bin/env python3
"""Session metrics from Claude Code transcripts (method A15). Standard library only.

Reads ~/.claude/projects/<folder>/<session>.jsonl and <session>/subagents/agent-*.jsonl.
Per session: cost in input-equivalents (input 1x, cache write 1.25x, cache read 0.1x,
output 5x), list-price dollars by model (PRICES below), peak context, spend made above
150k context, agents by type, errors by kind, typed user messages, cache idle rewrites,
peer messages out.

  session_metrics.py                     sessions of the current folder's project
  session_metrics.py --block             3 lines for the lead note (CLAUDE_CODE_SESSION_ID)
  session_metrics.py --all               every project
  session_metrics.py --project DIR       a project by its working directory
  session_metrics.py --since 2026-12-01  sessions with activity on or after a date (UTC)
  session_metrics.py --anatomy           start-up tokens by origin, tool-result tokens by tool
  session_metrics.py --json              machine-readable
  session_metrics.py --anonymise         hash session ids and project names

Traps handled: one response spans several transcript lines, so each message id counts
once, taking the max of each usage field. Images in tool results count ~1.5k tokens, not
their base64 length. Calibration: the provider bill counts about 1.25x this estimate.
Env: CC_CLAUDE_HOME overrides ~/.claude (tests).
"""
import argparse
import collections
import datetime as dt
import glob
import hashlib
import json
import os
import re
import sys

HOME = os.environ.get("CC_CLAUDE_HOME") or os.path.join(os.path.expanduser("~"), ".claude")

# $ per million tokens: input, output, cache write 5m, cache write 1h, cache read.
# Source: Anthropic list prices as cached 2026-11-03. Update the date when you change it.
PRICES_DATE = "2026-11-03"
PRICES = {
    "claude-fable-5-2":  (8.00, 40.00, 10.00, 16.00, 0.20),
    "claude-fable-5-1":  (10.00, 50.00, 12.50, 20.00, 1.00),
    "claude-fable-5":    (10.00, 50.00, 12.50, 20.00, 1.00),
    "claude-opus-5-5":   (4.00, 20.00, 5.00, 8.00, 0.20),
    "claude-opus-5":     (5.00, 25.00, 6.25, 10.00, 0.50),
    "claude-opus-4-8":   (5.00, 25.00, 6.25, 10.00, 0.50),
    "claude-opus-4-7":   (5.00, 25.00, 6.25, 10.00, 0.50),
    "claude-opus-4-6":   (5.00, 25.00, 6.25, 10.00, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00, 2.50, 4.00, 0.10),
    "claude-sonnet-5":   (2.00, 10.00, 2.50, 4.00, 0.20),
    "claude-sonnet-4-6": (3.00, 15.00, 3.75, 6.00, 0.30),
    "claude-haiku-5-5":  (0.10, 0.50, 0.125, 0.20, 0.01),
    "claude-haiku-4-5":  (1.00, 5.00, 1.25, 2.00, 0.10),
}
HIGH_CTX = 150000
IDLE_WRITE = 20000
TTL_LEAD, TTL_AGENT = 3600, 300
IMAGE_TOKENS = 1500

ERROR_KINDS = [
    ("shell fork", re.compile(r"fork: |Resource temporarily unavailable|signal pipe|cygheap", re.I)),
    ("user declined", re.compile(r"user doesn't want to proceed|user declined|rejected by the user", re.I)),
    ("permission denied", re.compile(r"Permission for this action was denied|permission denied|not allowed", re.I)),
    ("network", re.compile(r"ECONN|ETIMEDOUT|ENOTFOUND|fetch failed|network|socket hang up|TLS", re.I)),
    ("API", re.compile(r"API Error|overloaded|rate limit|\b5\d\d\b.*error", re.I)),
    ("nonzero exit", re.compile(r"Exit code [1-9]\d*", re.I)),
]


def ts(s):
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except (AttributeError, ValueError):
        return None


def price(model):
    if model in PRICES:
        return PRICES[model]
    for k in sorted(PRICES, key=len, reverse=True):   # dated or suffixed ids
        if model and model.startswith(k):
            return PRICES[k]
    return None


def text_of(content):
    if isinstance(content, str):
        return content
    out = []
    for b in content or []:
        if isinstance(b, dict):
            if b.get("type") == "text":
                out.append(b.get("text", ""))
            elif b.get("type") == "tool_result":
                out.append(text_of(b.get("content")))
    return "\n".join(out)


def est_tokens(content):
    """Token estimate for a tool result: chars/4, images ~1.5k each."""
    if isinstance(content, str):
        return len(content) // 4
    n = 0
    for b in content or []:
        if isinstance(b, dict):
            if b.get("type") == "image":
                n += IMAGE_TOKENS
            else:
                n += len(b.get("text", "") or "") // 4
    return n


def error_kind(text, denial):
    if denial:
        return "user declined" if "user" in str(denial).lower() else "permission denied"
    for kind, rx in ERROR_KINDS:
        if rx.search(text or ""):
            return kind
    return "other"


def read_transcript(path, ttl):
    """Return a dict of raw facts for one transcript file."""
    msgs = {}                 # message id -> {usage max, model, t}
    order = []
    tool_names = {}           # tool_use_id -> name
    r = {"typed": 0, "peer_out": 0, "errors": collections.Counter(), "agents_spawned": collections.Counter(),
         "tool_tokens": collections.Counter(), "big_results": [], "startup": collections.Counter(),
         "first_t": None, "last_t": None, "title": None, "custom_title": None, "agent_type": None}
    seen_assistant = False
    try:
        f = open(path, encoding="utf-8", errors="replace")
    except OSError:
        return None
    with f:
        for line in f:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            t = ts(o.get("timestamp"))
            if t:
                r["first_t"] = r["first_t"] or t
                r["last_t"] = t
            typ = o.get("type")
            r["agent_type"] = r["agent_type"] or o.get("agentType") or o.get("subagent_type")
            if typ == "custom-title":
                r["custom_title"] = o.get("customTitle")
            elif typ == "ai-title":
                r["title"] = o.get("aiTitle")
            elif typ == "attachment" and not seen_assistant:
                a = o.get("attachment") or {}
                r["startup"]["attachment:" + str(a.get("type", "?"))] += len(json.dumps(a)) // 4
            elif typ == "assistant":
                seen_assistant = True
                m = o.get("message") or {}
                if m.get("model") == "<synthetic>" or o.get("isApiErrorMessage"):
                    r["errors"]["API"] += 1
                    continue
                mid = m.get("id") or o.get("uuid")
                u = m.get("usage") or {}
                cc = u.get("cache_creation") or {}
                rec = msgs.get(mid)
                if rec is None:
                    rec = msgs[mid] = {"model": m.get("model"), "t": t, "in": 0, "cw": 0, "cw1h": 0, "cr": 0, "out": 0}
                    order.append(mid)
                for k, v in (("in", u.get("input_tokens")), ("cw", u.get("cache_creation_input_tokens")),
                             ("cw1h", cc.get("ephemeral_1h_input_tokens")),
                             ("cr", u.get("cache_read_input_tokens")), ("out", u.get("output_tokens"))):
                    rec[k] = max(rec[k], v or 0)
                for b in m.get("content") or []:
                    if isinstance(b, dict) and b.get("type") == "tool_use":
                        tool_names[b.get("id")] = b.get("name")
                        inp = b.get("input") or {}
                        if b.get("name") in ("Agent", "Task"):
                            r["agents_spawned"][inp.get("subagent_type") or "general-purpose"] += 1
                        elif b.get("name") == "SendMessage" and inp.get("message"):
                            r["peer_out"] += 1
            elif typ == "user":
                origin = o.get("origin")
                if isinstance(origin, dict) and origin.get("kind") == "human":
                    r["typed"] += 1
                content = (o.get("message") or {}).get("content")
                if not isinstance(content, list):
                    continue
                for b in content:
                    if not (isinstance(b, dict) and b.get("type") == "tool_result"):
                        continue
                    name = tool_names.get(b.get("tool_use_id"), "?")
                    n = est_tokens(b.get("content"))
                    r["tool_tokens"][name] += n
                    if name in ("Read", "Bash") and n > 5000:
                        r["big_results"].append((name, n))
                    body = text_of(b.get("content"))
                    if "Shell cwd was reset" in body:
                        r["errors"]["cwd drift"] += 1
                    if b.get("is_error"):
                        r["errors"][error_kind(body, o.get("toolDenialKind"))] += 1

    cost = dollars = high = 0.0
    peak = idle = 0
    prev_t = None
    unpriced = set()
    for mid in order:
        m = msgs[mid]
        ctx = m["in"] + m["cw"] + m["cr"]
        ie = m["in"] + 1.25 * m["cw"] + 0.1 * m["cr"] + 5 * m["out"]
        cost += ie
        peak = max(peak, ctx)
        if ctx > HIGH_CTX:
            high += ie
        p = price(m["model"])
        if p:
            cw5 = max(m["cw"] - m["cw1h"], 0)
            dollars += (m["in"] * p[0] + m["out"] * p[1] + cw5 * p[2] + m["cw1h"] * p[3] + m["cr"] * p[4]) / 1e6
        elif m["model"]:
            unpriced.add(m["model"])
        if prev_t and m["t"] and m["t"] - prev_t > ttl and m["cw"] >= IDLE_WRITE:
            idle += 1
        prev_t = m["t"] or prev_t
    first = msgs[order[0]] if order else None
    r.update(cost=cost, dollars=dollars, high=high, peak=peak, idle_rewrites=idle, responses=len(order),
             unpriced=sorted(unpriced), models=sorted({m["model"] for m in msgs.values() if m["model"]}),
             start_ctx=(first["in"] + first["cw"] + first["cr"]) if first else 0)
    return r


def session(path):
    sid = os.path.basename(path)[:-6]
    lead = read_transcript(path, TTL_LEAD)
    if lead is None:
        return None
    agents = collections.defaultdict(lambda: {"count": 0, "cost": 0.0, "dollars": 0.0, "start": [], "peak": 0})
    for ap in sorted(glob.glob(os.path.join(path[:-6], "subagents", "agent-*.jsonl"))):
        a = read_transcript(ap, TTL_AGENT)
        if not a or not a["responses"]:
            continue
        meta = None
        for mp in (ap[:-6] + ".meta.json",):
            try:
                with open(mp, encoding="utf-8") as f:
                    meta = json.load(f)
            except (OSError, ValueError):
                pass
        kind = (meta or {}).get("agentType") or a["agent_type"] or "unknown"
        g = agents[kind]
        g["count"] += 1
        g["cost"] += a["cost"]
        g["dollars"] += a["dollars"]
        g["start"].append(a["start_ctx"])
        g["peak"] = max(g["peak"], a["peak"])
        for k, v in a["errors"].items():
            lead["errors"][k] += v
    total_cost = lead["cost"] + sum(g["cost"] for g in agents.values())
    total_dollars = lead["dollars"] + sum(g["dollars"] for g in agents.values())
    return {
        "session": sid, "project": os.path.basename(os.path.dirname(path)),
        "title": lead["custom_title"] or lead["title"] or "",
        "start": lead["first_t"], "end": lead["last_t"],
        "cost_ie": round(total_cost), "lead_cost_ie": round(lead["cost"]), "dollars": round(total_dollars, 2),
        "peak_ctx": lead["peak"], "start_ctx": lead["start_ctx"], "spend_above_150k_ie": round(lead["high"]),
        "agents_spawned": dict(lead["agents_spawned"]),
        "agents": {k: {"count": g["count"], "cost_ie": round(g["cost"]), "dollars": round(g["dollars"], 2),
                       "start_ctx_avg": round(sum(g["start"]) / len(g["start"])) if g["start"] else 0,
                       "peak": g["peak"]} for k, g in agents.items()},
        "errors": dict(lead["errors"]), "typed_messages": lead["typed"],
        "cache_idle_rewrites": lead["idle_rewrites"], "peer_messages_out": lead["peer_out"],
        "models": lead["models"], "unpriced_models": lead["unpriced"],
        "_anatomy": {"startup": dict(lead["startup"]), "tool_tokens": dict(lead["tool_tokens"]),
                     "big_results": lead["big_results"]},
    }


def project_folder(cwd):
    return re.sub(r"[^A-Za-z0-9]", "-", os.path.abspath(cwd))


def find_paths(a):
    base = os.path.join(HOME, "projects")
    if a.block:
        sid = os.environ.get("CLAUDE_CODE_SESSION_ID")
        if not sid:
            sys.exit("CLAUDE_CODE_SESSION_ID is not set")
        return glob.glob(os.path.join(base, "*", sid + ".jsonl"))
    if a.all:
        return glob.glob(os.path.join(base, "*", "*.jsonl"))
    folder = project_folder(a.project or os.getcwd())
    paths = glob.glob(os.path.join(base, folder, "*.jsonl"))
    if not paths:   # folder names can differ in case or drive-letter form
        for d in glob.glob(os.path.join(base, "*")):
            if os.path.basename(d).lower() == folder.lower():
                paths = glob.glob(os.path.join(d, "*.jsonl"))
    return paths


def anon(s):
    return hashlib.sha256(s.encode()).hexdigest()[:10]


def k(n):
    return "%.0fk" % (n / 1000.0) if n >= 1000 else str(int(n))


def fmt_errors(e):
    return ", ".join("%s %d" % (k_, v) for k_, v in sorted(e.items(), key=lambda x: -x[1])) or "none"


def block_lines(s):
    agents = ", ".join("%s %d" % (t, v["count"]) for t, v in s["agents"].items()) or "none"
    return [
        "Cost: %s input-eq (~$%.2f list); peak context %s; spend above 150k %s" % (
            k(s["cost_ie"]), s["dollars"], k(s["peak_ctx"]), k(s["spend_above_150k_ie"])),
        "Agents: %s; errors: %s" % (agents, fmt_errors(s["errors"])),
        "Typed messages %d; peer messages out %d; cache idle rewrites %d" % (
            s["typed_messages"], s["peer_messages_out"], s["cache_idle_rewrites"]),
    ]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Claude Code session metrics")
    ap.add_argument("--block", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--project")
    ap.add_argument("--since")
    ap.add_argument("--anatomy", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--anonymise", "--anonymize", action="store_true")
    a = ap.parse_args(argv)

    since = None
    if a.since:
        since = dt.datetime.strptime(a.since, "%Y-%m-%d").replace(tzinfo=dt.timezone.utc).timestamp()
    rows = []
    for p in sorted(find_paths(a)):
        s = session(p)
        if not s or (since and (s["end"] or 0) < since):
            continue
        if a.anonymise:
            s["session"], s["project"], s["title"] = anon(s["session"]), anon(s["project"]), ""
        rows.append(s)
    rows.sort(key=lambda s: s["start"] or 0)

    if not rows:
        print("no sessions found")
        return 1
    if a.json:
        for s in rows:
            if not a.anatomy:
                s.pop("_anatomy")
        print(json.dumps(rows if len(rows) > 1 or not a.block else rows[0], indent=1))
        return 0
    if a.block:
        print("\n".join(block_lines(rows[0])))
        return 0
    for s in rows:
        day = dt.datetime.fromtimestamp(s["start"] or 0, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")
        print("%s  %s  %s" % (day, s["session"][:8], s["title"][:60]))
        for line in block_lines(s):
            print("  " + line)
        if s["unpriced_models"]:
            print("  unpriced models (add to PRICES): " + ", ".join(s["unpriced_models"]))
        if a.anatomy:
            an = s["_anatomy"]
            print("  start-up: %s first context; %s" % (k(s["start_ctx"]), ", ".join(
                "%s %s" % (o, k(v)) for o, v in sorted(an["startup"].items(), key=lambda x: -x[1])) or "no attachments"))
            print("  tool results: " + ", ".join("%s %s" % (t, k(v)) for t, v in sorted(
                an["tool_tokens"].items(), key=lambda x: -x[1])))
            if an["big_results"]:
                print("  big results: " + ", ".join("%s %s" % (t, k(n)) for t, n in an["big_results"]))
    if len(rows) > 1:
        print("TOTAL %d sessions: %s input-eq, ~$%.2f list (prices as of %s; bill ~1.25x)" % (
            len(rows), k(sum(s["cost_ie"] for s in rows)), sum(s["dollars"] for s in rows), PRICES_DATE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
