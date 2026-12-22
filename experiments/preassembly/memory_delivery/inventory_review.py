"""Pure gap check on a synthetic/stage listing; never reads or activates a bundle."""
from collections import Counter
import json
from pathlib import Path
import re
import unicodedata


def _safe(path):
    return (type(path) is str and bool(path) and "\\" not in path and ":" not in path
            and all(v not in ("",".","..") for v in path.split("/"))
            and all(not unicodedata.category(c).startswith("C") for c in path))


def _fold(path):
    return unicodedata.normalize("NFC", path).casefold()


def review(template, platform, rows, staged_paths):
    """Caller supplies *independently enumerated* filenames; no file opener.
    Even a fully populated worksheet does not inspect bytes, parse SPDX, grant
    rights, validate the OS trust chain or prove clean-system portability.
    """
    required = set(template["commonRequiredRoles"]) | set(template["platformRequiredRoles"][platform])
    allowed = required | set(template["optionalRoles"])
    needed = set(template["inventoryRowFields"])
    issues, seen, roles = set(), [], set()
    listed = [x for x in staged_paths if _safe(x)]
    if len(listed) != len(staged_paths):
        issues.add("invalid staged path")
    staged = set(listed)
    for row in rows:
        if not isinstance(row,dict) or not needed <= set(row):
            issues.add("incomplete inventory row")
            continue
        if not all(isinstance(row[k],str) and row[k].strip() for k in needed):
            issues.add("empty inventory field")
            continue
        path, role = row["path"], row["role"]
        if not _safe(path):
            issues.add("invalid inventory path")
            continue
        seen.append(path)
        if role not in allowed:
            issues.add("unclassified artifact: "+path)
        roles.add(role)
        if not re.fullmatch(r"[0-9a-f]{64}", row["sha256"]):
            issues.add("invalid digest field: "+path)
        if row["redistributionReview"] != "reviewed" or row["licenseExpression"].upper() in ("NONE","NOASSERTION","UNKNOWN"):
            issues.add("rights review outstanding: "+path)
        for field in ("licenseTextPath","noticePath"):
            if not _safe(row[field]) or row[field] not in staged:
                issues.add("missing "+field+": "+path)
    if len(seen) != len(set(seen)) or len(listed) != len(staged):
        issues.add("duplicate path")
    if any(n > 1 for n in Counter(map(_fold, set(seen)|staged)).values()):
        issues.add("ambiguous case or Unicode normalization")
    issues.update("unlisted: "+p for p in staged-set(seen))
    issues.update("not staged: "+p for p in set(seen)-staged)
    issues.update("required class has no row: "+v for v in required-roles)
    return {"platform":platform, "gaps":sorted(issues),
            "worksheetConsistent":not issues, "bytesVerified":False, "releaseApproved":False}


if __name__ == "__main__":
    cfg = json.loads(Path(__file__).with_name("release_inventory.json").read_text(encoding="utf-8"))
    print(json.dumps([review(cfg,p,[],[]) for p in cfg["platformRequiredRoles"]], indent=2))
