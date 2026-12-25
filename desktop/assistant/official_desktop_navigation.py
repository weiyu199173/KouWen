"""Private local selection for a future explicit official Desktop navigation.

This is not the official navigation transport, permission to open a view, or
evidence of a current official Session. Only a still-current original accepted
reply in its original paired launch is eligible for the later *live* official
Host/Client check. No command, HTTP route, new task, URL, model or device.
"""
from dataclasses import dataclass,field
import os
from pathlib import Path
import re
import stat

from . import delegation,dsh_project,task_history
from .official_desktop_link import OfficialDesktopLink,_AcceptedOfficialSession


def _directory(path):
    try:
        info=path.lstat()
        if (not path.is_absolute() or path.resolve(strict=True)!=path
                or not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.getuid()
                or info.st_mode&0o022):
            return None
        return info.st_dev,info.st_ino
    except (OSError,ValueError,RuntimeError):
        return None


@dataclass(frozen=True,slots=True,repr=False,eq=False)
class _DesktopProfile:
    home: Path
    home_identity: tuple
    profile_identity: tuple

    def current(self):
        return (_directory(self.home)==self.home_identity
                and _directory(self.home/"profiles"/"desktop")==self.profile_identity)


def capture_desktop_profile(home):
    """Only the launcher's already selected local DSH_HOME directory metadata.

    Never read settings, history, credentials, environment from another process
    or an arbitrary renderer-supplied path. Missing/unsafe metadata disables
    navigation without altering the existing text/audio task.
    """
    if not isinstance(home,Path):return None
    home_identity=_directory(home)
    profile_identity=_directory(home/"profiles"/"desktop")
    if home_identity is None or profile_identity is None:return None
    fact=_DesktopProfile(home,home_identity,profile_identity)
    return fact if fact.current() else None


@dataclass(frozen=True,slots=True,repr=False,eq=False)
class _BubbleSelection:
    # Private process-local facts. Never serialize into a renderer snapshot.
    host: object = field(repr=False)
    link: OfficialDesktopLink = field(repr=False)
    process: object = field(repr=False)
    profile: _DesktopProfile = field(repr=False)
    view: tuple = field(repr=False)
    receipt: _AcceptedOfficialSession = field(repr=False)
    observation: task_history.Observation = field(repr=False)

    @property
    def session_id(self):
        return self.receipt.session_id


def _owned_launch_current(host,link,process,profile):
    from .dsh import DshGateway
    try:
        pid=process.pid
        return (not host._closing and host._canonical_workbench
                and type(link) is OfficialDesktopLink and not link.is_loopback_fixture
                and host.dsh is link and link.process is process
                and host._official_nav_profile is profile and type(profile) is _DesktopProfile
                and profile.current() and type(pid) is int and pid>1
                and not DshGateway._natural_leader_exited(process)
                and os.getpgid(pid)==os.getsid(pid)==pid)
    except (OSError,AttributeError,TypeError,ValueError,RuntimeError):
        return False


def _selector(value):
    # Use only the public, existing local task/turn and random displayed
    # history scope. Not an official SessionId, profile path, URL, or authority.
    return (type(value) is dict and set(value)=={"scope","taskId","revision","turn"}
            and all(type(value[k]) is str and re.fullmatch(r"[0-9a-f]{32}",value[k])
                    for k in ("scope","taskId"))
            and all(type(value[k]) is int and 0<value[k]<2**53 for k in ("revision","turn")))


def _resolve_locked(host,selector):
    if not _selector(selector):return None
    link=host.dsh;launch=host._official_nav_launch
    if launch is None:return None
    if (launch[0] is not link
            or not _owned_launch_current(host,link,launch[1],launch[2])):
        # Once this launch/profile is observed lost or replaced, do not
        # revive the old selection even if directory names return later.
        host._official_nav_launch=None
        return None
    view=host._task_history_view
    ticket=host._task_history_ticket
    brief=host._native_text_brief
    task=host._dsh_task
    app=host.assistant
    if (view is None or view[1]!=selector["scope"] or type(ticket) is not task_history.Observation
            or brief is None or host._local_reply is not None or host._dsh_paused
            or host.phase!="done" or host._reply_source!="dsh_text_reply"
            or task is None or host._dsh_completed is not task or not host._task_matches(task)
            or ticket.task is not task or brief[0] is not task or brief[2]!=ticket.turn
            or brief[3][-1:]!=["reply"] or ticket.receiver!="deepseek" or ticket.kind!="text"
            or (task.task_id,task.revision,ticket.turn)!=(selector["taskId"],selector["revision"],selector["turn"])
            or view[0]!=(app,host.dsh_project,ticket.epoch,host._task_history_clear_serial)):
        return None
    receipt=brief[1].official_session
    if (type(receipt) is not _AcceptedOfficialSession or receipt.link is not link
            or receipt.fixture or receipt.observation is not ticket
            or not link.owns_accepted_session(receipt) or host._dsh_view is not receipt.owner
            or receipt.owner[0] is not app or receipt.owner[1:]!=(app.path,host.dsh_project,task.project_stamp)
            or link.model_posts!=1 or not delegation.current(app,task)
            or not dsh_project.matches(app.path,host.dsh_project,task.project_stamp)):
        return None
    association=task_history.official_session_association(app,host.dsh_project,epoch=ticket.epoch,
        task_id=task.task_id,revision=task.revision,turn=ticket.turn)
    if (association is None or association.receiver!="deepseek" or association.status!="reply"
            or association.session_id!=receipt.session_id):
        return None
    if not _owned_launch_current(host,link,launch[1],launch[2]):
        host._official_nav_launch=None
        return None
    return _BubbleSelection(host,link,launch[1],launch[2],view,receipt,ticket)


def resolve_current_bubble(host,selector):
    """Existing trusted Host's private resolver; *not* a renderer endpoint.

    Only successful current reply with original accepted receipt, exact
    current durable history and original live selected Desktop launch.
    Historical rows lacking that current receipt remain unselectable. A
    separately authenticated official runtime must still verify existence,
    state, profile and actual native peer before any explicit navigation.
    """
    with host.lock:
        return _resolve_locked(host,selector)


def selection_current(host,selection):
    """Re-read authoritative original local facts, never trust a cached target."""
    if type(selection) is not _BubbleSelection or selection.host is not host:return False
    with host.lock:
        ticket=selection.observation
        other=_resolve_locked(host,dict(scope=selection.view[1],taskId=ticket.task.task_id,
            revision=ticket.task.revision,turn=ticket.turn))
        return (other is not None and other.link is selection.link
                and other.process is selection.process and other.profile is selection.profile
                and other.view is selection.view and other.receipt is selection.receipt
                and other.observation is ticket)
