"""Run from the repository root. A claim is an empty commit unique to one attempt."""
import re
import subprocess
import sys
import uuid


def git(*args):
    return subprocess.check_output(["git", *args], text=True).rstrip("\n")


def parse(branch):
    match = re.fullmatch(r"agent/([a-z][a-z0-9-]{1,31})/issue-([1-9][0-9]*)", branch)
    if not match:
        raise SystemExit("使用 agent/<小写编号>/issue-<正整数>")
    return match.groups()


def reserve(branch, base):
    _, issue = parse(branch)
    lock = "refs/heads/claim/issue-" + issue
    work = "refs/heads/" + branch
    if git("ls-remote", "--exit-code", "origin", "refs/heads/main").split()[0] != base:
        raise SystemExit("main 已变化，请重新同步")
    if git("ls-remote", "origin", lock, work):
        raise SystemExit("已有认领或分支，请查看 Issue")
    # Concurrent attempts create sibling commits, even with identical account and clock.
    marker = git("commit-tree", base + "^{tree}", "-p", base, "-m",
                 f"Claim {branch} {uuid.uuid4().hex}")
    git("push", "--atomic", "origin", marker + ":" + lock, marker + ":" + work)
    return marker


def claim(agent, issue):
    branch = f"agent/{agent}/issue-{issue}"
    parse(branch)
    if git("status", "--porcelain") or git("branch", "--list", branch):
        raise SystemExit("需要干净工作区及未使用的本地分支名")
    git("fetch", "origin", "refs/heads/main:refs/remotes/origin/main")
    base = git("rev-parse", "origin/main")
    if git("rev-parse", "HEAD") != base:
        raise SystemExit("请从最新 origin/main 开始")
    state = subprocess.check_output(
        ["gh", "issue", "view", issue, "--json", "state", "--jq", ".state"], text=True)
    if state.strip() != "OPEN":
        raise SystemExit("Issue 未开放")
    marker = reserve(branch, base)
    print("远端认领成功", branch, marker, flush=True)
    git("switch", "-c", branch, marker)
    git("branch", "--set-upstream-to=origin/" + branch)
    print("可直接开工，建议在 Issue 记录分支和计划")


def check(branch, base, head):
    if not branch.startswith("agent/") or len(branch.split("/")) < 3:
        raise SystemExit("使用 agent/<编号>/<主题>")
    git("check-ref-format", "--branch", branch)
    git("diff", "--check", base + "..." + head)
    # Free topics need no issue, registration, file list or claim marker.
    if not re.fullmatch(r"agent/[^/]+/issue-[1-9][0-9]*", branch):
        return
    issue = branch.rsplit("-", 1)[1]
    lock = "refs/remotes/origin/claim/issue-" + issue
    if not git("for-each-ref", "--format=%(refname)", lock):
        return
    subject = git("show", "-s", "--format=%s", lock)
    if not re.fullmatch("Claim " + re.escape(branch) + " [a-f0-9]{32}", subject):
        raise SystemExit("分支不匹配认领记录")
    git("merge-base", "--is-ancestor", lock, head)


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 3 and args[0] == "claim":
        claim(*args[1:])
    elif len(args) == 4 and args[0] == "check":
        check(*args[1:])
    else:
        raise SystemExit("python3 scripts/agent_task.py claim <agent-id> <issue-number>")
