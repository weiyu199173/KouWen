"""Private DSH worker. The pet channel sends explicit text only."""
from dataclasses import dataclass
import json
import os
import re
from pathlib import Path
import shutil
import signal
import subprocess
import threading
import time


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


@dataclass(frozen=True,slots=True)
class DesktopScopeSuggestion:
    # Trusted private pipe projection, not a device grant. Only the explicit
    # fake fixture can return this type instead of an ordinary string.
    text:str
    need:str|None
    task_id:str
    revision:int
    request_id:str


class DshGateway:
    def __init__(self, key, *, fixture_port=None, runtime_root=None, native_text_only=False,
                 team_fixture=False, team_consent=None, natural_access=None,natural_team_access=None,
                 scope_request_fixture=False, natural_scope_request_access=None):
        if type(scope_request_fixture) is not bool or scope_request_fixture and (
                key!='offline-fixture' or type(fixture_port) is not int or not 0<fixture_port<65536
                or native_text_only is not False or team_fixture or team_consent is not None
                or natural_access is not None or natural_team_access is not None):
            raise ValueError('Only explicit local desktop scope-request fixture allowed')
        if natural_scope_request_access is not None:
            from .natural_team_fixture import NaturalScopeRequestFixtureAccess
            if (type(natural_scope_request_access) is not NaturalScopeRequestFixtureAccess
                    or scope_request_fixture or key!='offline-fixture' or fixture_port is not None
                    or native_text_only is not True or team_fixture or team_consent is not None
                    or natural_access is not None or natural_team_access is not None):
                raise ValueError('Only owned fake continuous scope-request fixture allowed')
        self._natural_scope_request_access=natural_scope_request_access
        self.is_natural_scope_request_fixture=natural_scope_request_access is not None
        self.is_scope_request_fixture=scope_request_fixture or self.is_natural_scope_request_fixture
        if type(team_fixture) is not bool or team_fixture and (
                native_text_only is not True or key != "offline-fixture" or fixture_port is not None):
            raise ValueError("Invalid isolated Team fixture")
        if natural_access is not None:
            from .natural_dsh import NaturalDshAccess
            if (type(natural_access) is not NaturalDshAccess or team_fixture or team_consent is not None
                    or key!="offline-fixture" or fixture_port is None or native_text_only is not True
                    or natural_access.port!=fixture_port):
                raise ValueError("Natural DSH requires its exact private bounded relay")
        if natural_team_access is not None:
            from .natural_team_fixture import NaturalTeamFixtureAccess
            if (type(natural_team_access) is not NaturalTeamFixtureAccess or natural_access is not None
                    or team_fixture or team_consent is not None or fixture_port is not None
                    or key!="offline-fixture" or native_text_only is not True):
                raise ValueError("Only explicit owned natural Team fixture allowed")
        self._natural_access=natural_access
        self._natural_team_access=natural_team_access
        self.is_natural_team_fixture=natural_team_access is not None
        self.is_natural_dsh=natural_access is not None
        self._bounded_group=self.is_natural_dsh or self.is_natural_team_fixture or self.is_scope_request_fixture
        if self._bounded_group and not (os.name=="posix" and hasattr(os,"WNOWAIT") and Path("/proc/self/stat").is_file()):
            raise ValueError("Natural DSH needs independently observed Linux worker groups")
        from .team_consent import TeamCloudConsent
        if team_consent is not None and (type(team_consent) is not TeamCloudConsent or team_fixture
                or fixture_port is not None or native_text_only is not True or not key
                or key.strip()=="offline-fixture"):
            raise ValueError("真实团队仅限本机明确本轮目标及费用授权。")
        self._team_consent=team_consent
        self.is_team_mode=team_fixture or self.is_natural_team_fixture or team_consent is not None
        self.team_source="deepseek_team" if team_consent is not None else "dsh_voice_team_fixture" if self.is_natural_team_fixture else "dsh_local_fixture"
        self.team_complete_status="team-complete" if team_consent is not None else "fixture-complete"
        if type(native_text_only) is not bool:
            raise ValueError("Invalid native text-only configuration")
        self._native_text_only = native_text_only
        if not key or not key.strip():
            raise ValueError("启用 --dsh 需要设置 DEEPSEEK_API_KEY。")
        if fixture_port is not None and key != "offline-fixture":
            raise ValueError("回环测试只允许假密钥。")
        if native_text_only and key.strip()=="offline-fixture" and fixture_port is None and not team_fixture and not self.is_natural_team_fixture and not self.is_natural_scope_request_fixture:
            raise ValueError("原生 DSH 回环假密钥只能用于独立本机测试，不发送到真实服务。")
        self.is_team_fixture = team_fixture or self.is_natural_team_fixture
        self.is_loopback_fixture = (fixture_port is not None or self.is_team_fixture or self.is_natural_scope_request_fixture) and not (natural_access is not None and natural_access.real)
        self._node = _selected_node(runtime_root) if runtime_root is not None else None
        self._env = {k: os.environ[k] for k in
                     ("PATH", "SystemRoot", "TEMP", "TMP", "TMPDIR") if k in os.environ}
        self._env["DEEPSEEK_API_KEY"] = key
        if fixture_port is not None:
            self._env["XK_FIXTURE_PORT"] = str(fixture_port)
        if team_consent is not None:self._env["XK_DSH_TEAM_CLOUD_APPROVED"]="1"
        if native_text_only:
            # Trusted launch configuration only, not inherited from a page,
            # user text, model reply or the surrounding environment.
            self._env["XK_DSH_NATIVE_TEXT_ONLY"] = "1"
        self._guard = threading.Lock()
        self._process = None
        self._draining = {}
        self._waiting = None  # (scope, request id, unique waiter); never authority
        self._owner = None
        self._active = self._scope = self._ticket = None

    def _start(self):
        if self.is_team_fixture and not self.is_natural_team_fixture:
            # The ordinary bundled provider is NEVER a Team fallback. Only
            # the explicit test launcher supplies a bounded loopback worker.
            raise RuntimeError("Isolated Team worker required")
        node = self._node if self._node is not None else shutil.which("node")
        if not node:
            raise RuntimeError("Node.js unavailable")
        if self._team_consent is not None:
            import resource
            if resource.getrlimit(resource.RLIMIT_CORE)!=(0,0):
                raise RuntimeError("Team core dump guard unavailable")
        entry = _AGENT_PACKAGE / ("team-worker.mjs" if self._team_consent else "pet.ts")
        env=self._env
        if self.is_scope_request_fixture:
            env={**env,"XK_DSH_SCOPE_REQUEST_FIXTURE":"1"}
        if self.is_natural_scope_request_fixture:
            # Retain the once-only scope-request SDK profile; native text
            # display here adds only its bounded real progress observer.
            env={**env,"XK_FIXTURE_PORT":str(self._natural_scope_request_access._launch_config_after_current_check()["fixturePort"]),
                 "XK_DSH_SCOPE_REQUEST_PROGRESS":"1"}
            env.pop("XK_DSH_NATIVE_TEXT_ONLY",None)
        if self.is_natural_team_fixture:
            entry=_AGENT_PACKAGE/"experiments/native-team/voice-worker.mjs"
            env={**env,"XK_DSH_VOICE_TEAM_FIXTURE":json.dumps(self._natural_team_access._launch_config_after_current_check())}
        if self._natural_access is not None:
            env={**env,"XK_DSH_PUBLIC_SEARCH":json.dumps(self._natural_access.launch_config())}
        return subprocess.Popen([node, str(entry)], cwd=entry.parent, env=env,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL,
                                start_new_session=(self.is_team_mode or self._bounded_group) and os.name=="posix",
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    @staticmethod
    def _natural_leader_exited(process):
        # Do not reap the private group leader until the whole inherited
        # process group is observed inactive. Its retained PID prevents
        # unrelated process-group ID reuse during our cleanup.
        return os.waitid(os.P_PID,process.pid,os.WEXITED|os.WNOHANG|os.WNOWAIT) is not None

    @staticmethod
    def _natural_group_live(pid):
        # Only inspect the process identity/state fields, never cmdline,
        # environment, open files or contents. The locked SDK inherits this
        # exact new session/group; unobserved cleanup is not a successful exit.
        for proc in Path("/proc").iterdir():
            if not proc.name.isdecimal():continue
            try:
                if proc.stat().st_uid!=os.getuid():continue
                fields=(proc/"stat").read_bytes().rsplit(b")",1)[1].split()
            except (FileNotFoundError,ProcessLookupError):continue
            if len(fields)<4:raise RuntimeError("Worker group observation incomplete")
            if int(fields[3])==pid and fields[0] not in (b"Z",b"X"):
                return True
        return False

    def _drain_natural(self,process):
        deadline=time.monotonic()+1.
        while time.monotonic()<deadline and not self._natural_leader_exited(process):
            time.sleep(.02)
        # An exited-but-unreaped leader still reserves the original identity.
        # Check it is our own fresh session before any signal. No signal after
        # reaping it, and no fallback to an arbitrary/reused numeric PGID.
        if os.getpgid(process.pid)!=process.pid or os.getsid(process.pid)!=process.pid:
            return False
        if self._natural_group_live(process.pid):
            os.killpg(process.pid,signal.SIGKILL)
        deadline=time.monotonic()+1.
        while time.monotonic()<deadline:
            if self._natural_leader_exited(process) and not self._natural_group_live(process.pid):
                return type(process.wait(timeout=.05)) is int
            time.sleep(.02)
        return False

    def natural_shutdown_confirmed(self,timeout=3.):
        if not self._bounded_group:return False
        with self._guard:events=tuple(self._draining.values())
        until=time.monotonic()+timeout
        for event in events:
            if not event.wait(max(0.,until-time.monotonic())):return False
        with self._guard:return self._process is None and not self._draining and self._waiting is None

    def _reset_locked(self):
        process = self._process
        self._process = self._owner = self._active = self._scope = self._ticket = None
        if process is None:
            return

        # Detach the old admission synchronously. Its slot is only reusable
        # after observing the exact Popen child's exit, not after sending EOF.
        # This is NOT a statement about remote requests, other descendants,
        # input-device releases or the effect of an already-posted operation.
        finished = self._draining[process] = threading.Event()
        def close_pipe(stream):
            try:
                stream.close()
            except (OSError, ValueError):
                pass

        def drain():
            threading.Thread(target=close_pipe, args=(process.stdin,), daemon=True).start()
            try:
                if self._bounded_group:
                    if self._drain_natural(process):
                        with self._guard:self._draining.pop(process,None)
                    return
                try:
                    result = process.wait(timeout=1.0)
                except subprocess.TimeoutExpired:
                    # The official Team worker and SDK subprocess share an
                    # independently started Linux process group. Only kill
                    # that witnessed self-owned live group, never another
                    # launch or an arbitrary process. Ordinary paths unchanged.
                    group_killed=False
                    if self.is_team_mode and os.name=="posix" and process.poll() is None:
                        try:
                            if os.getpgid(process.pid)==process.pid:
                                os.killpg(process.pid,signal.SIGKILL)
                                group_killed=True
                        except (ProcessLookupError,PermissionError):
                            pass
                    if not group_killed and process.poll() is None:process.kill()
                    result = process.wait(timeout=1.0)
                if type(result) is int:
                    with self._guard:
                        self._draining.pop(process, None)
            except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
                pass  # unobserved exit retains its gate
            finally:
                finished.set()
                # Buffered readers or inherited pipe writers might still be stuck.
                # This cannot hold the Host lock or turn a request into a retry.
                close_pipe(process.stdout)

        threading.Thread(target=drain, name="xk-dsh-close", daemon=True).start()

    def reset(self, request_id=None):
        if self._natural_access is not None:self._natural_access.revoke(request_id=request_id)
        if self._natural_team_access is not None:self._natural_team_access.revoke(request_id=request_id)
        if self._natural_scope_request_access is not None:self._natural_scope_request_access.revoke(request_id=request_id)
        with self._guard:
            if self._waiting is not None and (request_id is None or self._waiting[1] == request_id):
                self._waiting = None
            if request_id is None or self._active == request_id:
                self._reset_locked()

    def reset_task(self, task_id, revision):
        """Stop only the worker owned by this task version; an old stop cannot close its successor."""
        scope = _task_scope(task_id, revision)
        if scope is None:
            raise ValueError("Missing delegation identity")
        if self._natural_access is not None:self._natural_access.revoke(scope)
        if self._natural_team_access is not None:self._natural_team_access.revoke(scope)
        if self._natural_scope_request_access is not None:self._natural_scope_request_access.revoke(scope)
        with self._guard:
            if self._waiting is not None and self._waiting[0] == scope:
                self._waiting = None
            if self._scope == scope:
                self._reset_locked()

    def _reset_ticket(self, ticket):
        with self._guard:
            if self._ticket is ticket:
                if self._natural_team_access is not None and self._active is not None:
                    self._natural_team_access.revoke(request_id=self._active)
                if self._natural_scope_request_access is not None and self._active is not None:
                    self._natural_scope_request_access.revoke(request_id=self._active)
                self._reset_locked()

    def can_accept_team_goal(self,text):
        return self._team_consent is not None and self._team_consent.can_accept(text)

    def ask(self, owner, request_id, text, admit, *, task_id=None, revision=None, current=None,
            on_progress=None, team_turn=None, on_team_progress=None,natural_successor=None,scope_request_turn=None,
            natural_ticket=None):
        if natural_successor is not None and self._natural_access is None:raise ValueError("No natural successor capability")
        if natural_ticket is not None and (self._natural_access is None or natural_successor is not None):
            raise ValueError("No exact reserved natural-language turn")
        if self._team_consent is not None and (
                not callable(current) or current() is not True or
                not self._team_consent.bind(text,task_id,revision,team_turn)):
            raise ValueError("本轮团队确认不匹配或已失效。")
        if self._natural_scope_request_access is not None:
            if (type(text) is not str or not text.strip() or len(text)>2000 or "\x00" in text
                    or not callable(current) or not callable(on_progress)
                    or team_turn is not None or on_team_progress is not None):
                raise ValueError("Exact complete fake voice scope request required")
            access=self._natural_scope_request_access
            ticket=access.bind(_task_scope(task_id,revision),request_id,scope_request_turn,current)
            try:
                def progress(stage):
                    if access._current(ticket):on_progress(stage)
                answer=self._exchange(owner,request_id,{"goal":text},
                    lambda:admit() is True and access.admit(ticket) is True,
                    task_id=task_id,revision=revision,current=lambda:access._current(ticket,False),
                    on_progress=progress)
                if not access._current(ticket):
                    self.reset_task(task_id,revision)
                    raise RuntimeError("Retired scope-request fixture")
                return answer
            finally:access.finish(ticket)
        if scope_request_turn is not None:raise ValueError("No owned voice scope-request capability")
        if self._natural_team_access is not None:
            if (type(text) is not str or not text.strip() or len(text)>2000 or "\x00" in text
                    or not callable(on_team_progress)):
                raise ValueError("Exact complete fake voice-Team turn required")
            access=self._natural_team_access
            ticket=access.bind(_task_scope(task_id,revision),request_id,team_turn,current)
            try:
                def team_progress(observation):
                    if not access._current(ticket):raise RuntimeError("Retired Team fixture")
                    on_team_progress(observation)
                def progress(stage):
                    if on_progress is not None and access._current(ticket):on_progress(stage)
                answer=self._exchange(owner,request_id,{"goal":text},
                    lambda:admit() is True and access.admit(ticket) is True,
                    task_id=task_id,revision=revision,current=lambda:access._current(ticket,False),
                    on_progress=progress if on_progress is not None else None,
                    team_turn=team_turn,on_team_progress=team_progress)
                if not access._current(ticket):
                    # The exact scope only. A closing capability may veto the
                    # last private pipe reply even if the caller's current
                    # witness has not yet observed its independent revocation.
                    self.reset_task(task_id,revision)
                    raise RuntimeError("Retired Team fixture")
                return answer
            finally:access.finish(ticket)
        if self._natural_access is not None:
            access=self._natural_access
            scope=_task_scope(task_id,revision)
            if natural_ticket is None:
                ticket=access.bind(text,scope,request_id,current,successor=natural_successor)
            else:
                ticket=natural_ticket
                if not access.claim_worker(ticket,text,scope,request_id,current):
                    # A stale or duplicate worker must not retire somebody
                    # else's active claim or consume a new local binding.
                    raise ValueError("Retired or nonmatching local natural-language turn")
            try:
                # Both natural modes use the same independent capability
                # veto as well as the exact Host/source witness.
                def progress(stage):
                    if on_progress is not None and access._current(ticket):on_progress(stage)
                answer=self._exchange(owner,request_id,{"goal":text},
                    lambda:admit() is True and access.admit(ticket) is True,
                    task_id=task_id,revision=revision,current=lambda:access._current(ticket,False),
                    on_progress=progress if on_progress is not None else None)
                if not access._current(ticket):
                    self.reset_task(task_id,revision)
                    raise RuntimeError("Retired natural-language turn")
                return access.complete(ticket,answer)
            finally:access.finish(ticket)
        return self._exchange(owner, request_id, {"goal": text}, admit,
                              task_id=task_id, revision=revision, current=current, on_progress=on_progress,
                              team_turn=team_turn, on_team_progress=on_team_progress)

    def _exchange(self, owner, request_id, content, admit, *, timeout=65,
                  task_id=None, revision=None, current=None, before_write=None, on_progress=None,
                  team_turn=None, on_team_progress=None):
        scope = _task_scope(task_id, revision)
        if self._team_consent is not None and (set(content)!={"goal"} or
                not self._team_consent.allow_payload(content["goal"],task_id,revision,team_turn)):
            raise ValueError("本轮团队确认不匹配或已失效。")
        team = self.is_team_mode
        if team:
            if (scope is None or type(team_turn) is not int or not 0<team_turn<2**53
                    or not callable(on_team_progress)):
                raise ValueError("Exact isolated Team turn required")
        elif team_turn is not None or on_team_progress is not None:
            raise ValueError("Team unavailable in ordinary text")
        if self.is_scope_request_fixture and (scope is None or set(content)!={'goal'}):
            raise ValueError('Desktop scope request requires exact text delegation')
        if scope is not None and not callable(current):
            raise ValueError("Scoped turn requires a local currentness check")
        if on_progress is not None and (not self._native_text_only or scope is None or not callable(on_progress)):
            raise ValueError("Progress only for the exact native text channel")
        if (set(content) not in ({"goal"}, {"goal", "png"}) or
                self._native_text_only and set(content)!={"goal"}):
            raise ValueError("Invalid private payload")
        if current is not None and current() is not True:
            raise RuntimeError("Retired")
        # This metadata stays in the local envelope. The worker never adds it
        # to the prompt or treats it as a model/tool/input permission.
        metadata = {"taskId": task_id, "revision": revision} if scope is not None else {}
        if team:
            metadata["turn"] = team_turn
        wire = json.dumps({"id": request_id, **metadata, **content}, ensure_ascii=False).encode() + b"\n"
        ticket = object()
        drain_deadline = time.monotonic() + 2.25
        restarted = waited = spawn_reserved = False
        waiter = (scope, request_id, ticket)
        try:
            while True:
                # An explicit turn which waited for a previous process to exit
                # may have expired meanwhile. Do not create its successor or
                # burn its admission on this stale request. No caller callback
                # under _guard; the actual payload still has a separate veto.
                if (waited or spawn_reserved) and current is not None and current() is not True:
                    raise RuntimeError("Retired")
                with self._guard:
                    if (waited or spawn_reserved) and self._waiting is not waiter:
                        raise RuntimeError("Retired")
                    if self._waiting is not None and self._waiting is not waiter:
                        raise RuntimeError("Busy")
                    if self._active is not None:
                        raise RuntimeError("Busy")
                    if self._owner != owner or self._scope != scope:
                        self._reset_locked()
                    elif self._process is not None and (
                            self._natural_leader_exited(self._process) if self._bounded_group
                            else self._process.poll() is not None):
                        self._reset_locked()
                        restarted = True
                    for old in tuple(self._draining):
                        if not self._bounded_group and type(old.poll()) is int:  # positively observed direct child exit
                            self._draining.pop(old, None)
                    if not self._draining:
                        if self._process is None:
                            if not spawn_reserved:
                                # Even instant predecessor exit is a handoff. Reserve
                                # the empty slot before rechecking scope outside this
                                # lock. A matching reset cancels the reservation.
                                self._waiting = waiter
                                spawn_reserved = True
                                continue
                            if self._team_consent is not None and not self._team_consent.allow_payload(
                                    content["goal"],task_id,revision,team_turn):
                                raise RuntimeError("Team consent expired")
                            self._process = self._start()
                            self._owner, self._scope = owner, scope
                        process = self._process
                        self._active, self._ticket = request_id, ticket
                        break
                    self._waiting = waiter
                    stopped = next(iter(self._draining.values()))
                # Wait outside the Host and gateway locks. This explicit new turn
                # has not been admitted or written; no failed call is replayed.
                waited = True
                left = drain_deadline-time.monotonic()
                if left <= 0 or not stopped.wait(left):
                    raise RuntimeError("Previous worker exit unconfirmed")
                with self._guard:
                    if any(event is stopped and (self._bounded_group or type(old.poll()) is not int)
                           for old,event in self._draining.items()):
                        raise RuntimeError("Previous worker exit unconfirmed")
                # The one authoritative admit/current check below still occurs
                # immediately before the first pipe write. Spawn alone sends nothing.
        finally:
            with self._guard:
                if self._waiting is waiter:
                    self._waiting = None
        deadline = time.monotonic()+timeout
        timer = threading.Timer(timeout, self._reset_ticket, args=(ticket,))
        timer.daemon = True
        timer.start()
        try:
            # admit() owns the single send decision and must run exactly once.
            # All external callbacks run outside _guard (Host may call reset under its lock).
            if admit() is not True or current is not None and current() is not True:
                raise RuntimeError("Withdrawn")
            with self._guard:
                if self._ticket is not ticket:
                    raise RuntimeError("Retired")
            if before_write is not None and before_write() is not True:
                raise RuntimeError("Target permission expired")
            if self._team_consent is not None and not self._team_consent.allow_payload(
                    content["goal"],task_id,revision,team_turn,consume=True):
                raise RuntimeError("Team consent expired")
            # After this boundary the bytes might already have reached the provider.
            # Don't block local cancellation on IPC or try to replay an uncertain send.
            process.stdin.write(wire)
            process.stdin.flush()
            def report(stage):
                # A local pipe flush is not evidence of remote receipt.
                # The observer cannot authorize, replay or hold _guard.
                if on_progress is not None:
                    try:
                        on_progress(stage)
                    except Exception:
                        pass
            report("handoff")
            last_seq = last_rank = 0
            last_team = None
            team_frames = 0
            stages = {"sdk_received": 1, "model_step": 2, "text_formed": 3}
            while True:
                line = process.stdout.readline(262145)
                if not line.endswith(b"\n") or len(line) > 262144:
                    raise ValueError("Incomplete response")
                reply = json.loads(line, object_pairs_hook=_unique_reply_fields)
                if not isinstance(reply, dict) or reply.get("id") != request_id:
                    raise ValueError("Invalid response")
                if scope is not None and (reply.get("taskId") != task_id
                                          or type(reply.get("revision")) is not int or reply["revision"] != revision):
                    raise ValueError("Mismatched delegation response")
                if (self._native_text_only or self.is_scope_request_fixture) and time.monotonic() >= deadline:
                    raise RuntimeError("Expired")
                if team and (type(reply.get("turn")) is not int or reply["turn"] != team_turn):
                    raise ValueError("Mismatched Team turn")
                if reply.get("kind") == "team_progress":
                    if not team or set(reply) != {"id","kind","team",*metadata} or team_frames >= 64:
                        raise ValueError("Invalid Team observation envelope")
                    from .team_observation import normalize_team, advances_team
                    observation = normalize_team(reply["team"], task_id, revision, team_turn, source=self.team_source)
                    if observation is None or not advances_team(last_team, observation):
                        raise ValueError("Invalid Team observation")
                    if current() is not True:
                        raise RuntimeError("Retired")
                    with self._guard:
                        if self._ticket is not ticket:
                            raise RuntimeError("Retired")
                    team_frames += 1
                    if observation != last_team:
                        last_team = observation
                        # Same gateway admission and currentness, no browser
                        # metadata or producer prose crosses this callback.
                        on_team_progress(observation)
                    continue
                if reply.get("kind") != "progress":
                    break
                if team:
                    raise ValueError("Ordinary progress cannot impersonate Team")
                stage, sequence = reply.get("stage"), reply.get("sequence")
                if (not self._native_text_only or scope is None or
                        set(reply) != {"id","kind","stage","sequence",*metadata} or
                        type(stage) is not str or stage not in stages or type(sequence) is not int or
                        sequence != last_seq+1 or not last_rank < stages[stage] <= 3 or
                        (last_rank == 0 and stages[stage] != 1)):
                    raise ValueError("Invalid native progress")
                if current() is not True:
                    raise RuntimeError("Retired")
                with self._guard:
                    if self._ticket is not ticket:
                        raise RuntimeError("Retired")
                last_seq, last_rank = sequence, stages[stage]
                report(stage)
            if team:
                if reply.get("kind") == "team_failure":
                    if set(reply) != {"id","kind",*metadata}:
                        raise ValueError("Invalid Team failure")
                    raise RuntimeError("Incomplete Team result")
                if last_team is None or last_team["status"] != self.team_complete_status:
                    raise ValueError("Unconfirmed whole-team result")
            category = reply.get("category")
            failed = (reply.get("kind") == "turn_failure"
                      and set(reply) == {"id", "kind", "category", *metadata}
                      and type(category) is str and category in _FAILURE_CATEGORIES)
            expected={"id","kind","text",*metadata}
            need=None
            if self.is_scope_request_fixture and "scopeRequest" in reply:
                need=reply["scopeRequest"]
                if type(need) is not str or need not in ("observe","operate"):
                    raise ValueError("Invalid desktop scope request")
                expected.add("scopeRequest")
            if not failed and (set(reply) != expected or reply.get("kind") != "suggestion"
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
                if self.is_scope_request_fixture:self._reset_locked()
            if self.is_scope_request_fixture:
                if not self.natural_shutdown_confirmed() or current() is not True:
                    raise RuntimeError("Desktop scope-request worker exit or currentness unconfirmed")
                return DesktopScopeSuggestion(reply["text"],need,task_id,revision,request_id)
            return reply["text"]
        except Exception:
            self._reset_ticket(ticket)
            raise
        finally:
            timer.cancel()
