#!/usr/bin/env python3
"""Copy files to the shared folder for another session and print the Attachment lines (method A18).

  python share_file.py FILE [FILE ...]

Copies each file to $CC_SHARE (default <temp>/cc_share)/<session>/<YYYYMMDD-HHMM>-<name>,
where <session> is CLAUDE_CODE_SESSION_ID (or "nosession"), and prints one
`Attachment: <absolute path>` line per file, ready to paste into a SendMessage.
Refuses (exit 1, nothing copied) a secret-looking file (.env, settings.local.json,
private keys, credential files) or a text file with a secret-looking line (patterns
from staged_check.py; a line ending in `staged-check: ok` is skipped).
"""
import datetime as dt
import os
import re
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from staged_check import ALLOW, SECRETS  # noqa: E402

SECRET_NAMES = re.compile(
    r"(^|[\\/])(\.env(\.(?!example$|sample$|template$)[^\\/]*)?|settings\.local\.json|\.netrc|\.npmrc|\.pypirc|\.pgpass|\.git-credentials"
    r"|credentials(\.json)?|id_(rsa|dsa|ecdsa|ed25519)|[^\\/]*\.(pem|key|p12|pfx|keystore))$", re.I)
MAX_SCAN = 5 * 1024 * 1024


def secret_reason(path):
    if SECRET_NAMES.search(path):
        return "secret-looking file name"
    try:
        with open(path, "rb") as f:
            data = f.read(MAX_SCAN)
    except OSError as e:
        return "cannot read: %s" % e
    if b"\0" in data[:8192]:
        return None   # binary (image, PDF): names only
    for n, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
        if line.rstrip().endswith(ALLOW):
            continue
        for rx, label in SECRETS:
            if re.search(rx, line, re.I):
                return "line %d looks like a secret (%s)" % (n, label)
    return None


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    bad = []
    for p in argv:
        if not os.path.isfile(p):
            bad.append("%s: not a file" % p)
            continue
        r = secret_reason(p)
        if r:
            bad.append("%s: %s" % (p, r))
    if bad:
        print("share_file: nothing copied. Ask the user before sharing these:\n  " + "\n  ".join(bad), file=sys.stderr)
        return 1
    root = os.environ.get("CC_SHARE") or os.path.join(tempfile.gettempdir(), "cc_share")
    folder = os.path.join(root, os.environ.get("CLAUDE_CODE_SESSION_ID") or "nosession")
    os.makedirs(folder, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M")
    for p in argv:
        name = os.path.basename(p)
        dst = os.path.abspath(os.path.join(folder, "%s-%s" % (stamp, name)))
        n = 1
        while os.path.exists(dst):   # same name twice in a minute: never overwrite
            n += 1
            dst = os.path.abspath(os.path.join(folder, "%s-%d-%s" % (stamp, n, name)))
        shutil.copyfile(p, dst)
        print("Attachment: " + dst.replace("\\", "/"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
