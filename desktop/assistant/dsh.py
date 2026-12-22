"""Private DSH worker. The pet channel sends explicit text only."""
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import threading


_AGENT_PACKAGE = Path(__file__).resolve().parents[2] / "packages" / "xk-agent"
_RUNTIME_PACKAGES = ("@deepseek-ai/dsh", "@deepseek-ai/dsh-sdk-client")


def _selected_node(runtime_root):
    """Validate a locally configured Node tree without invoking its executable."""
    root = Path(runtime_root)
    if not root.is_absolute():
        raise ValueError("XUKONG_DSH_NODE_ROOT 须是已准备好的 Node 运行时绝对路径。")
    node = root / "node.exe" if os.name == "nt" else root / "bin" / "node"
    try:
        executable = node.is_file() and os.access(node, os.X_OK)
    except OSError:
        executable = False
    if not executable:
        raise ValueError("所选 DSH 运行时缺少可执行 Node。未使用系统 Node。")
    try:
        if not all((_AGENT_PACKAGE / key).is_file() for key in ("pet.ts", "desktop.patch.yml")):
            raise ValueError
        pinned = json.loads((_AGENT_PACKAGE / "package.json").read_text(encoding="utf-8"))["dependencies"]
        if pinned[_RUNTIME_PACKAGES[0]] != pinned[_RUNTIME_PACKAGES[1]]:
            raise ValueError
        for name in _RUNTIME_PACKAGES:
            installed = json.loads((_AGENT_PACKAGE / "node_modules" / name / "package.json")
                                   .read_text(encoding="utf-8"))
            if (not isinstance(pinned[name], str) or installed["version"] != pinned[name]
                    or installed["name"] != name):
                raise ValueError
    except (OSError, ValueError, TypeError, KeyError):
        raise ValueError("应用随附的 DSH 入口、配置、CLI 或 SDK 不完整或版本与应用不符。未使用系统 Node。") from None
    return str(node)


def _task_scope(task_id, revision):
    if task_id is None and revision is None:
        return None  # Legacy standalone tools have no host delegation.
    if (type(task_id) is not str or re.fullmatch(r"[0-9a-f]{32}", task_id) is None
            or type(revision) is not int or not 1 <= revision <= (1 << 53) - 1):
        raise ValueError("Invalid delegation identity")
    return task_id, revision


_FAILURE_CATEGORIES = frozenset({"credentials", "quota", "rate_limited", "connection"})


def _unique_reply_fields(pairs):
    # JSON's default last-key-wins behavior could turn a retired reply id
    # into a current one. Reject ambiguity before displaying a suggestion.
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate response field")
    return result


class DshTurnFailure(Exception):
    def __init__(self, category):
        super().__init__("DSH turn failed")
        self.category = category


class DshGateway:
    def __init__(self, key, *, fixture_port=None, runtime_root=None):
        if not key or not key.strip():
            raise ValueError("启用 --dsh 需要设置 DEEPSEEK_API_KEY。")
        if fixture_port is not None and key != "offline-fixture":
            raise ValueError("回环测试只允许假密钥。")
        self._node = _selected_node(runtime_root) if runtime_root is not None else None
        self._env = {k: os.environ[k] for k in
                     ("PATH", "SystemRoot", "TEMP", "TMP", "TMPDIR") if k in os.environ}
        self._env["DEEPSEEK_API_KEY"] = key
        if fixture_port is not None:
            self._env["XK_FIXTURE_PORT"] = str(fixture_port)
        self._guard = threading.Lock()
        self._process = None
        self._owner = None
        self._active = self._scope = self._ticket = None

    def _start(self):
        node = self._node if self._node is not None else shutil.which("node")
        if not node:
            raise RuntimeError("Node.js unavailable")
        entry = _AGENT_PACKAGE / "pet.ts"
        return subprocess.Popen([node, str(entry)], cwd=entry.parent, env=self._env,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def _reset_locked(self):
        process = self._process
        self._process = self._owner = self._active = self._scope = self._ticket = None
        if process is None:
            return

        def drain():
            # A large frame may still be blocked in a pipe write. Ensure
            # closing the buffered stream cannot wait forever for its lock.
            deadline = threading.Timer(5, process.kill)
            deadline.daemon = True
            deadline.start()
            try:
                process.stdin.close()
            except OSError:
                pass
            try:
                process.wait()
            finally:
                deadline.cancel()
            process.stdout.close()

        # Never wait for Node or a pipe while holding the desktop state lock.
        threading.Thread(target=drain, name="xk-dsh-close", daemon=False).start()

    def reset(self, request_id=None):
        with self._guard:
            if request_id is None or self._active == request_id:
                self._reset_locked()

    def reset_task(self, task_id, revision):
        """Stop only the worker owned by this task version; an old stop cannot close its successor."""
        scope = _task_scope(task_id, revision)
        if scope is None:
            raise ValueError("Missing delegation identity")
        with self._guard:
            if self._scope == scope:
                self._reset_locked()

    def _reset_ticket(self, ticket):
        with self._guard:
            if self._ticket is ticket:
                self._reset_locked()

    def ask(self, owner, request_id, text, admit, *, task_id=None, revision=None, current=None):
        return self._exchange(owner, request_id, {"goal": text}, admit,
                              task_id=task_id, revision=revision, current=current)

    def _exchange(self, owner, request_id, content, admit, *, timeout=65,
                  task_id=None, revision=None, current=None):
        scope = _task_scope(task_id, revision)
        if scope is not None and not callable(current):
            raise ValueError("Scoped turn requires a local currentness check")
        if set(content) not in ({"goal"}, {"goal", "png"}):
            raise ValueError("Invalid private payload")
        if current is not None and current() is not True:
            raise RuntimeError("Retired")
        # This metadata stays in the local envelope. The worker never adds it
        # to the prompt or treats it as a model/tool/input permission.
        metadata = {"taskId": task_id, "revision": revision} if scope is not None else {}
        wire = json.dumps({"id": request_id, **metadata, **content}, ensure_ascii=False).encode() + b"\n"
        ticket = object()
        with self._guard:
            if self._active is not None:
                raise RuntimeError("Busy")
            restarted = False
            if self._owner != owner or self._scope != scope:
                self._reset_locked()
            elif self._process is not None and self._process.poll() is not None:
                # Only replace a worker known dead before this new turn. A
                # failed write/read below is never retried or replayed.
                self._reset_locked()
                restarted = True
            if self._process is None:
                self._process = self._start()
                self._owner, self._scope = owner, scope
            process = self._process
            self._active, self._ticket = request_id, ticket
        timer = threading.Timer(timeout, self._reset_ticket, args=(ticket,))
        timer.daemon = True
        timer.start()
        try:
            # admit() owns the single send decision and must run exactly once.
            # All external callbacks run outside _guard (Host may call reset under its lock).
            if not admit() or current is not None and current() is not True:
                raise RuntimeError("Withdrawn")
            with self._guard:
                if self._ticket is not ticket:
                    raise RuntimeError("Retired")
            # After this boundary the bytes might already have reached the provider.
            # Don't block local cancellation on IPC or try to replay an uncertain send.
            process.stdin.write(wire)
            process.stdin.flush()
            line = process.stdout.readline(262145)
            if not line.endswith(b"\n") or len(line) > 262144:
                raise ValueError("Incomplete response")
            reply = json.loads(line, object_pairs_hook=_unique_reply_fields)
            if not isinstance(reply, dict) or reply.get("id") != request_id:
                raise ValueError("Invalid response")
            if scope is not None and (reply.get("taskId") != task_id
                                      or type(reply.get("revision")) is not int or reply["revision"] != revision):
                raise ValueError("Mismatched delegation response")
            category = reply.get("category")
            failed = (reply.get("kind") == "turn_failure"
                      and set(reply) == {"id", "kind", "category", *metadata}
                      and type(category) is str and category in _FAILURE_CATEGORIES)
            if not failed and (set(reply) != {"id", "kind", "text", *metadata} or reply.get("kind") != "suggestion"
                               or not isinstance(reply.get("text"), str) or not reply["text"].strip()):
                raise ValueError("Invalid suggestion")
            if current is not None and current() is not True:
                raise RuntimeError("Retired")
            with self._guard:
                if self._ticket is not ticket:
                    raise RuntimeError("Retired")
                if failed:
                    raise DshTurnFailure(category)  # reset the matching failed worker below
                self._active = self._ticket = None
                self.restarted = restarted
            return reply["text"]
        except Exception:
            self._reset_ticket(ticket)
            raise
        finally:
            timer.cancel()
