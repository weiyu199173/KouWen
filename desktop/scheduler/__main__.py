"""Interactive local CLI; JSON input is scoped, preverified evidence metadata."""
import argparse
import json
import sqlite3
import sys
import time

from . import Scheduler


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate field")
        result[key] = value
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, help="path to a dedicated local scheduler SQLite database")
    parser.add_argument("--project", required=True, help="human-chosen stable project identifier")
    parser.add_argument("--run", help="optional stable run identifier that must match if the database already exists")
    parser.add_argument("--now", type=int, help="explicit integer UTC epoch seconds for reproducible checks")
    parser.add_argument("operation", choices=("identity", "create", "control", "receipt", "tick", "snapshot", "history"),
                        help="keyword parameters as a JSON object on stdin; use {} for none")
    args = parser.parse_args(argv)
    try:
        raw = sys.stdin.buffer.read(65537)
        if len(raw) > 65536:
            raise ValueError("request too large")
        payload = json.loads(raw or b"{}", object_pairs_hook=_unique)
        if type(payload) is not dict or "now" in payload:
            raise ValueError("invalid request")
        scheduler = Scheduler(args.db, project_id=args.project, run_id=args.run)
        command = getattr(scheduler, args.operation)
        if args.operation not in ("identity", "history"):
            payload["now"] = int(time.time()) if args.now is None else args.now
        value = command(**payload)
    except (ValueError, TypeError, sqlite3.Error, OSError, RecursionError):
        message = {"ok": False, "error": "Scheduler request failed; check scope, clock or storage."}
        if args.operation == "control":
            message["controlOutcome"] = "unknown"
            message["next"] = "Safely check the exact operation receipt instead of issuing a new control."
        print(json.dumps(message), file=sys.stderr)
        return 2
    print(json.dumps({"ok": True, "result": value}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
