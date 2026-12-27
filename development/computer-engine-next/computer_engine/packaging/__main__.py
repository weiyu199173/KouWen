"""CLI for isolated release candidate checks; no installation or signing."""
import argparse
import json
from pathlib import Path
from .manifest import TARGETS, create_manifest, verify_bundle

def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("create", allow_abbrev=False)
    a.add_argument("stage", type=Path)
    a.add_argument("target", choices=sorted(TARGETS))
    b = sub.add_parser("verify", allow_abbrev=False)
    b.add_argument("stage", type=Path)
    b.add_argument("manifest", type=Path)
    args = p.parse_args(argv)
    try:
        if args.command == "create":
            result = create_manifest(args.stage, args.target)
        else:
            result = verify_bundle(args.stage, json.loads(args.manifest.read_text()))
    except (ValueError, TypeError, OSError) as exc:
        p.exit(2, f"error: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
