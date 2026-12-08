#!/usr/bin/env python3
"""Away mode mailer (brief A20). Sends the mails hooks/away_notify.py queued and waits for replies.

Usage:
  away_mail.py flush [--send]          Mail every queued item (outbox/ -> pending/).
                                       Without --send (the default) it is a dry run: the mail is written to
                                       sent/<code>.eml and nothing leaves the machine.
  away_mail.py serve [--send] [--reply-dir DIR] [--interval S] [--timeout S] [--once]
                                       Background loop for the one mailer session: flush, then look for a
                                       reply carrying a pending code. Exits 0 with "REPLY <code> <session> <cwd>"
                                       and the reply text (also saved to replies/<code>.txt) when one comes,
                                       "AWAY OFF" when the flag file is gone, "TIMEOUT" after --timeout.
                                       Replies come from IMAP (--send) or, for tests and dry runs, from
                                       *.eml / *.txt files in --reply-dir.
  away_mail.py env                     Print which mail settings are set (names only, never values).

Settings (environment; or --env-file FILE, loaded at runtime and never printed):
  AWAY_MAIL_TO, AWAY_MAIL_FROM, AWAY_SMTP_HOST, AWAY_SMTP_PORT (587), AWAY_SMTP_USER, AWAY_SMTP_PASSWORD,
  AWAY_IMAP_HOST, AWAY_IMAP_USER, AWAY_IMAP_PASSWORD (default to the SMTP user and password).
Folders: $CC_AWAY_DIR or ~/.claude/away_mail (not 'away': on Windows it would clash with the AWAY flag); flag file $CC_AWAY_FLAG or ~/.claude/AWAY.
Standard library only.
"""
import argparse
import email
import email.policy
import glob
import imaplib
import json
import os
import re
import sys
import time
from email.message import EmailMessage

HOME = os.path.expanduser("~")
TAG = "X-Claude-Away"
SEND_NAMES = ("AWAY_MAIL_TO", "AWAY_SMTP_HOST", "AWAY_SMTP_USER", "AWAY_SMTP_PASSWORD")
ALL_NAMES = SEND_NAMES + ("AWAY_MAIL_FROM", "AWAY_SMTP_PORT", "AWAY_IMAP_HOST", "AWAY_IMAP_USER", "AWAY_IMAP_PASSWORD")


def away_dir():
    return os.environ.get("CC_AWAY_DIR") or os.path.join(HOME, ".claude", "away_mail")


def flag_path():
    return os.environ.get("CC_AWAY_FLAG") or os.path.join(HOME, ".claude", "AWAY")


def sub(name):
    p = os.path.join(away_dir(), name)
    os.makedirs(p, exist_ok=True)
    return p


def load_env_file(path):
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*?)\s*$", line)
            if m and m.group(1) in ALL_NAMES and m.group(1) not in os.environ:
                os.environ[m.group(1)] = m.group(2).strip("'\"")


def build(item):
    msg = EmailMessage()
    msg["Subject"] = "[%s] %s" % (item["code"], item["headline"])
    msg["To"] = os.environ.get("AWAY_MAIL_TO", "you@example.invalid")
    msg["From"] = os.environ.get("AWAY_MAIL_FROM") or os.environ.get("AWAY_SMTP_USER") or "claude@example.invalid"
    msg[TAG] = item["code"]  # marks our own notice: a self-addressed copy in the inbox is not a reply
    lines = list(item.get("facts", []))[:3]
    lines += ["", "Needs you: %s" % item.get("needs", "reply"),
              "", "Reply to this mail; keep %s in the subject. Your first lines go to the session." % item["code"]]
    msg.set_content("\n".join(lines) + "\n")
    return msg


def missing(names):
    return [n for n in names if not os.environ.get(n)]


def smtp_send(msg):
    import smtplib
    host, port = os.environ["AWAY_SMTP_HOST"], int(os.environ.get("AWAY_SMTP_PORT") or 587)
    with smtplib.SMTP(host, port, timeout=30) as s:
        s.starttls()
        s.login(os.environ["AWAY_SMTP_USER"], os.environ["AWAY_SMTP_PASSWORD"])
        s.send_message(msg)


def flush(send):
    if send:
        gone = missing(SEND_NAMES)
        if gone:
            print("not set: %s (nothing sent)" % ", ".join(gone), file=sys.stderr)
            return 3
    n = 0
    for path in sorted(glob.glob(os.path.join(sub("outbox"), "*.json"))):
        with open(path, encoding="utf-8") as f:
            item = json.load(f)
        msg = build(item)
        if send:
            smtp_send(msg)
        else:
            msg["X-Dry-Run"] = "yes"
            with open(os.path.join(sub("sent"), item["code"] + ".eml"), "wb") as f:
                f.write(bytes(msg))
        os.replace(path, os.path.join(sub("pending"), item["code"] + ".json"))
        n += 1
        print("%s %s: %s" % ("SENT" if send else "DRY-RUN", item["code"], item["headline"]))
    return 0


def reply_text(raw):
    """First lines of the plain-text body, without quoted history."""
    m = email.message_from_bytes(raw, policy=email.policy.default)
    if m.get("Subject") or m.get("From"):
        part = m.get_body(preferencelist=("plain",))
        body = part.get_content() if part is not None else ""
        subject = str(m.get("Subject", ""))
    else:
        body, subject = raw.decode("utf-8", "replace"), ""
    out = []
    for line in body.splitlines():
        if line.startswith(">") or re.match(r"^On .+ wrote:\s*$", line) or line.strip() == "--":
            break
        out.append(line.rstrip())
    return subject, "\n".join(out).strip()


def pending_codes():
    items = {}
    for path in glob.glob(os.path.join(sub("pending"), "*.json")):
        with open(path, encoding="utf-8") as f:
            it = json.load(f)
        items[it["code"]] = it
    return items


def replies_from_dir(d):
    for path in sorted(glob.glob(os.path.join(d, "*.eml")) + glob.glob(os.path.join(d, "*.txt"))):
        with open(path, "rb") as f:
            yield f.read()


def replies_from_imap():
    host = os.environ.get("AWAY_IMAP_HOST")
    if not host:
        return
    user = os.environ.get("AWAY_IMAP_USER") or os.environ.get("AWAY_SMTP_USER")
    pw = os.environ.get("AWAY_IMAP_PASSWORD") or os.environ.get("AWAY_SMTP_PASSWORD")
    with imaplib.IMAP4_SSL(host) as m:
        m.login(user, pw)
        m.select("INBOX")
        typ, data = m.search(None, "UNSEEN")
        for num in (data[0] or b"").split():
            typ, msg = m.fetch(num, "(RFC822)")
            if msg and isinstance(msg[0], tuple):
                yield msg[0][1]


def find_reply(codes, source):
    for raw in source:
        if email.message_from_bytes(raw, policy=email.policy.default).get(TAG):
            continue  # our own notice (mail to self), not a reply
        subject, text = reply_text(raw)
        hay = subject + "\n" + raw.decode("utf-8", "replace")[:4000]
        for code in codes:
            if re.search(r"\b%s\b" % re.escape(code), hay):
                return code, re.sub(r"\b%s\b" % re.escape(code), "", text).strip()
    return None


def serve(a):
    start = time.time()
    while True:
        if not os.path.exists(flag_path()):
            print("AWAY OFF")
            return 0
        try:
            rc = flush(a.send)
            if rc:
                return rc
            codes = pending_codes()
            hit = None
            if codes:
                source = replies_from_dir(a.reply_dir) if a.reply_dir else replies_from_imap()
                hit = find_reply(codes, source)
        except (OSError, EOFError, imaplib.IMAP4.error) as e:  # network or mailbox error: retry next round
            print("mail error (retrying): %s" % type(e).__name__, file=sys.stderr)
            codes, hit = {}, None
        if codes:
            if hit:
                code, text = hit
                it = codes[code]
                with open(os.path.join(sub("replies"), code + ".txt"), "w", encoding="utf-8") as f:
                    f.write(text + "\n")
                os.replace(os.path.join(sub("pending"), code + ".json"), os.path.join(sub("done"), code + ".json"))
                print("REPLY %s %s %s" % (code, it.get("session_id", ""), it.get("cwd", "")))
                print(text)
                return 0
        if a.once:
            print("NO REPLY")
            return 0
        if a.timeout and time.time() - start > a.timeout:
            print("TIMEOUT")
            return 0
        time.sleep(a.interval)  # background process waiting on a mailbox, never a foreground wait


def main(argv=None):
    ap = argparse.ArgumentParser(description="Away mode mailer (A20)")
    ap.add_argument("--env-file")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("flush"); p.add_argument("--send", action="store_true")
    p = sp.add_parser("serve"); p.add_argument("--send", action="store_true"); p.add_argument("--reply-dir")
    p.add_argument("--interval", type=float, default=60); p.add_argument("--timeout", type=float, default=0)
    p.add_argument("--once", action="store_true")
    sp.add_parser("env")
    a = ap.parse_args(argv)
    if a.env_file:
        load_env_file(a.env_file)
    if a.cmd == "env":
        for n in ALL_NAMES:
            print("%s: %s" % (n, "set" if os.environ.get(n) else "not set"))
        return 0
    if a.cmd == "flush":
        return flush(a.send)
    if not a.send and not a.reply_dir:
        print("dry-run serve needs --reply-dir (IMAP is used only with --send)", file=sys.stderr)
        return 2
    return serve(a)


if __name__ == "__main__":
    sys.exit(main())
