"""Safe SQLite inspection and snapshots for self-hosted bots."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

def connect_readonly(path):
    path = Path(path).resolve(strict=True)
    if not path.is_file():
        raise ValueError("not a regular file")
    return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5)

def inspect(path, full=False):
    with connect_readonly(path) as db:
        command = "PRAGMA integrity_check" if full else "PRAGMA quick_check"
        results = [r[0] for r in db.execute(command)]
        tables = db.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0]
    return {"name": Path(path).name, "ok": results == ["ok"], "check": "integrity" if full else "quick", "table_count": tables}

def sha256(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def snapshot(source, target):
    source, target = Path(source).resolve(strict=True), Path(target).absolute()
    if target.exists():
        raise FileExistsError("snapshot destination already exists")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".botdb-", dir=target.parent)
    os.close(fd)
    temp = Path(name)
    try:
        with connect_readonly(source) as src, sqlite3.connect(temp) as dst:
            src.backup(dst)
        if not inspect(temp, full=True)["ok"]:
            raise ValueError("snapshot failed SQLite integrity validation")
        digest = sha256(temp)
        # Atomic no-overwrite publication on the same filesystem.
        os.link(temp, target)
        return {"name": target.name, "ok": True, "sha256": digest}
    finally:
        temp.unlink(missing_ok=True)

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    c = sub.add_parser("check", help="Read-only check of one or more databases")
    c.add_argument("paths", nargs="+")
    c.add_argument("--full", action="store_true")
    s = sub.add_parser("snapshot", help="Create a consistent SQLite snapshot")
    s.add_argument("source")
    s.add_argument("target")
    v = sub.add_parser("verify", help="Verify a snapshot hash and SQLite integrity")
    v.add_argument("path")
    v.add_argument("expected_sha256")
    args = p.parse_args(argv)
    try:
        if args.action == "check":
            result = []
            for path in args.paths:
                try:
                    result.append(inspect(path, args.full))
                except (OSError, sqlite3.Error, ValueError) as exc:
                    result.append({"name":Path(path).name,"ok":False,"error":type(exc).__name__})
            ok = all(entry["ok"] for entry in result)
        elif args.action == "snapshot":
            result = snapshot(args.source, args.target)
            ok = result["ok"]
        else:
            digest = sha256(args.path)
            result = inspect(args.path, full=True)
            result["sha256_matches"] = digest == args.expected_sha256.lower()
            ok = result["ok"] and result["sha256_matches"]
            result["ok"] = ok
        print(json.dumps(result, indent=2))
        return 0 if ok else 1
    except (OSError, sqlite3.Error, ValueError) as exc:
        print(json.dumps({"ok":False,"error":type(exc).__name__}), file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
