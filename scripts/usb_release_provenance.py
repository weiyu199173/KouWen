#!/usr/bin/env python3
"""Fail-closed, offline validation of one private USB preview build."""
import argparse
import hashlib
import json
import re
import shutil
import stat
import tarfile
import zipfile
from pathlib import Path

REPO = "weiyu199173/xukong-kouwen"
REPO_ID = 1500092804
NATIVE_WORKFLOW = ".github/workflows/portable.yml"
NATIVE_NAME = "Portable engineering builds"
RELEASE_WORKFLOW = ".github/workflows/release-usb.yml"
NATIVE_STEP = "Check native libraries, OS floor and CPU inference"
UPLOAD_STEP = "Upload verified platform artifact"
HOSTS = {
    "macos-intel": "macos-15-intel",
    "macos-apple-silicon": "macos-15",
    "windows-x64": "windows-2022",
    "linux-x64": "ubuntu-24.04",
}
ARTIFACT_NAMES = {f"xukong-kouwen-{key}-engineering": key for key in HOSTS}
JOB_NAMES = {f"bundle ({key})": key for key in HOSTS}
LIMIT = 128 * 1024 * 1024  # per platform, before and after the outer ZIP
HEX40 = re.compile(r"[a-f0-9]{40}")
TAG = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+-preview\.[0-9]+")
COMMON_FILES = {"SHA256SUMS", "licenses/llama.cpp.txt", "使用说明.md", "第三方说明.md"}
DIRS = {"licenses", "models", "runtime"}


def need(condition, reason):
    if not condition:
        raise ValueError(reason)


def positive(number):
    return type(number) is int and number > 0


def unique_rows(response, field, names):
    rows = response[field]
    need(response["total_count"] == len(rows) == len(names),
         f"{field}: expected exactly {len(names)} records")
    by_name = {}
    ids = set()
    for row in rows:
        name = row["name"]
        identifier = row["id"]
        need(name in names and name not in by_name and positive(identifier) and identifier not in ids,
             f"{field}: unexpected name or duplicate record")
        by_name[name] = row
        ids.add(identifier)
    return by_name


def build_manifest(run, jobs, artifacts, dispatch, checkout, tree, workflow_ref,
                   build_run, release_run, tag):
    need(HEX40.fullmatch(dispatch) and dispatch == checkout and HEX40.fullmatch(tree),
         "dispatch and checked-out source must match exactly")
    need(workflow_ref == f"{REPO}/{RELEASE_WORKFLOW}@refs/heads/main",
         "expected the private release workflow on main")
    need(TAG.fullmatch(tag) and positive(build_run) and positive(release_run),
         "expected valid release tag and run IDs")
    need(run["id"] == build_run and run["head_sha"] == dispatch and
         run["head_branch"] == "main" and run["event"] in {"push", "workflow_dispatch"} and
         run["path"] == NATIVE_WORKFLOW and run["name"] == NATIVE_NAME and
         run["status"] == "completed" and run["conclusion"] == "success" and
         type(run["run_attempt"]) is int and run["run_attempt"] == 1,
         "native build run must be a completed first attempt on this exact release source")
    for field in ("repository", "head_repository"):
        source = run[field]
        need(source["id"] == REPO_ID and source["full_name"] == REPO and
             source["private"] is True, "native build source must be this private repository")

    named_jobs = unique_rows(jobs, "jobs", JOB_NAMES)
    named_artifacts = unique_rows(artifacts, "artifacts", ARTIFACT_NAMES)
    platforms = {}
    for key, host in HOSTS.items():
        job = named_jobs[f"bundle ({key})"]
        need(job["run_id"] == build_run and job["head_sha"] == dispatch and
             job["status"] == "completed" and job["conclusion"] == "success" and
             job["labels"] == [host], f"{key}: wrong native job source, runner or status")
        step_numbers = []
        for step_name in (NATIVE_STEP, UPLOAD_STEP):
            steps = [step for step in job["steps"] if step["name"] == step_name]
            need(len(steps) == 1 and steps[0]["status"] == "completed" and
                 steps[0]["conclusion"] == "success" and positive(steps[0]["number"]),
                 f"{key}: missing successful {step_name}")
            step_numbers.append(steps[0]["number"])
        need(step_numbers[0] < step_numbers[1], f"{key}: artifact uploaded before native checks")

        name = f"xukong-kouwen-{key}-engineering"
        artifact = named_artifacts[name]
        arun = artifact["workflow_run"]
        need(arun["id"] == build_run and arun["repository_id"] == REPO_ID and
             arun["head_repository_id"] == REPO_ID and arun["head_branch"] == "main" and
             arun["head_sha"] == dispatch, f"{key}: artifact does not belong to exact trusted run")
        size, digest = artifact["size_in_bytes"], artifact["digest"]
        need(artifact["expired"] is False and positive(size) and size <= LIMIT and
             re.fullmatch(r"sha256:[a-f0-9]{64}", digest), f"{key}: invalid artifact size or digest")
        platforms[key] = {
            "runner_label": host,
            "native_job_id": job["id"],
            "native_check": NATIVE_STEP,
            "artifact": {"id": artifact["id"], "name": name,
                         "size_in_bytes": size, "sha256": digest.removeprefix("sha256:")},
        }
    return {
        "schema": "xukong-kouwen-usb-build-provenance-v1",
        "repository": REPO, "repository_id": REPO_ID,
        "source_ref": "refs/heads/main",
        "source_commit": dispatch, "source_tree": tree,
        "release_tag": tag,
        "native_build": {"workflow": NATIVE_WORKFLOW, "run_id": build_run, "attempt": 1},
        "assembly": {"workflow": RELEASE_WORKFLOW, "run_id": release_run},
        "platforms": platforms,
    }


def member_files(windows):
    if windows:
        return COMMON_FILES | {"Start.cmd", "void.exe", "runtime/llama-server.exe"}
    return COMMON_FILES | {"Start.command", "void", "runtime/llama-server"}


def zip_members(archive, files, dirs):
    seen = set()
    total = 0
    for info in archive.infolist():
        name = info.filename.removesuffix("/")
        kind = stat.S_IFMT(info.external_attr >> 16)
        need(name not in seen and
             ((info.is_dir() and name in dirs and kind in {0, stat.S_IFDIR}) or
              (not info.is_dir() and name in files and kind in {0, stat.S_IFREG})) and
             not info.flag_bits & 1 and info.compress_type in {zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED},
             "artifact ZIP has unexpected member")
        seen.add(name)
        total += info.file_size
        need(total <= LIMIT, "artifact ZIP expands beyond platform limit")
    need((seen - dirs) == files, "artifact ZIP lacks exact platform files")


def tar_members(path):
    files = member_files(False)
    seen = set()
    total = 0
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            name = member.name
            need(name not in seen and ((member.isdir() and name in DIRS) or
                 (member.isfile() and name in files)) and not member.sparse,
                 "native TAR has unexpected member")
            seen.add(name)
            total += member.size
            need(total <= LIMIT, "native TAR expands beyond platform limit")
            if name in {"void", "Start.command", "runtime/llama-server"}:
                need(member.mode & 0o111, "native TAR executable bit is missing")
    need((seen - DIRS) == files, "native TAR lacks exact platform files")


def prepare_artifacts(manifest, archives, output):
    # Do not interpret any artifact archive before exact byte count and SHA-256 agree.
    need(set(manifest["platforms"]) == set(HOSTS), "unexpected platform set")
    output.mkdir(exist_ok=False)
    for key, suffix in ((p, ".zip") for p in HOSTS):
        original = archives / (key + suffix)
        record = manifest["platforms"][key]["artifact"]
        need(not original.is_symlink() and original.is_file() and
             original.stat().st_size == record["size_in_bytes"] <= LIMIT,
             f"{key}: artifact archive size does not match")
        with original.open("rb") as inp:
            need(hashlib.file_digest(inp, "sha256").hexdigest() == record["sha256"],
                 f"{key}: artifact archive SHA-256 does not match")
        stage = output / f"xukong-kouwen-{key}-engineering"
        stage.mkdir()
        with zipfile.ZipFile(original) as archive:
            if key == "windows-x64":
                files = member_files(True)
                zip_members(archive, files, DIRS)
                for name in sorted(files):
                    dest = stage / name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(name) as inp, dest.open("xb") as out:
                        shutil.copyfileobj(inp, out)
            else:
                name = f"{key}.tar.gz"
                zip_members(archive, {name}, set())
                dest = stage / name
                with archive.open(name) as inp, dest.open("xb") as out:
                    shutil.copyfileobj(inp, out)
                tar_members(dest)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_manifest(path, value):
    with path.open("x", encoding="utf-8", newline="\n") as out:
        out.write(json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="phase", required=True)
    validate = sub.add_parser("validate")
    for name in ("run", "jobs", "artifacts", "out"):
        validate.add_argument(f"--{name}", type=Path, required=True)
    for name in ("dispatch", "checkout", "tree", "workflow-ref", "tag"):
        validate.add_argument(f"--{name}", required=True)
    for name in ("build-run", "release-run"):
        validate.add_argument(f"--{name}", type=int, required=True)
    stage = sub.add_parser("stage")
    for name in ("manifest", "archives", "out"):
        stage.add_argument(f"--{name}", type=Path, required=True)
    args = ap.parse_args()
    try:
        if args.phase == "validate":
            result = build_manifest(*(read_json(p) for p in (args.run, args.jobs, args.artifacts)),
                                    args.dispatch, args.checkout, args.tree, args.workflow_ref,
                                    args.build_run, args.release_run, args.tag)
            write_manifest(args.out, result)
        else:
            prepare_artifacts(read_json(args.manifest), args.archives, args.out)
    except (ValueError, KeyError, TypeError, OSError, zipfile.BadZipFile, tarfile.TarError) as exc:
        ap.exit(1, f"Release provenance check failed: {exc}\n")


if __name__ == "__main__":
    main()
