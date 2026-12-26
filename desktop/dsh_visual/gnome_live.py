"""One real selected-window capability on the owning thread.

The root owns the task and native consent; there is no new task planner,
default screen permission, new backend session, or model-key discovery.
GNOME Portal's POINTER grant is seat-wide, not atomic selected-window input.
This bounded first acceptance path does one dynamic click, at most two
visual calls and independently captures the actual selected actor again.
"""
from contextlib import contextmanager
from dataclasses import dataclass, field
import secrets
import threading
import time

from desktop.assistant import delegation, visual_progress
from desktop.native.linux_owned_pointer_portal import OwnedPointerPortal
from desktop.native.linux_qa_pointer_release import QAPointerRelease
from .gnome_scoped import GnomeScopedWindow
from .gnome_motion import GnomeMotionBackend
from .observed_vision import DirectVisionReceiver
from .official_vision import OfficialVisualReceiver
from .pet_scope import BoundScreen
from .linked import run_linked
from .__main__ import Stop


@dataclass(eq=False, repr=False, frozen=True)
class SelectedWindowGrant:
    """Trusted root/native UI constructs this only after explicit disclosure.

    No renderer, model proposal, DSH task, CLI goal or environment variable
    can construct a permit through an ordinary command. The callbacks are
    in-process trusted owner witnesses, never external or model-provided.
    The actual OS and Shell-menu grants below are independently required.
    """
    app: object
    task: delegation.Delegation
    receiver: DirectVisionReceiver
    present: object       # explicit current user consent; thread-safe, no UI IPC
    target_allowed: object  # exact selected Surface in the local granted scope
    show_code: object       # trusted native UI shows only this ephemeral code
    selected: object        # trusted native notification; not a permission grant
    review: object          # scoped local action veto and independent observation
    deadline: float
    progress: object = None
    _used: bool = field(default=False, init=False)
    _lock: object = field(default_factory=threading.Lock, init=False, repr=False)

    def claim(self,app,task):
        with self._lock:
            if (self._used or self.app is not app or self.task is not task
                    or type(task) is not delegation.Delegation
                    or type(self.receiver) not in (DirectVisionReceiver,OfficialVisualReceiver)
                    or any(not callable(fn) for fn in (self.present,self.target_allowed,
                        self.show_code,self.selected,self.review))
                    or self.progress is not None and not callable(self.progress)
                    or type(self.deadline) not in (float,int)
                    or not time.monotonic()<self.deadline<=time.monotonic()+45
                    or self.present() is not True or not delegation.current(app,task)):
                return False
            object.__setattr__(self,"_used",True)
            return True


@dataclass(frozen=True)
class SelectedWindowResult:
    task_id: str
    revision: int
    status: str
    cleanup_known: bool
    uncertain_input: bool
    receipts: tuple  # original minimal native input states, no screen data
    readback_changed: bool = False
    model_done: bool = False


def run_selected_window(app,task,stop,grant,*,address,runtime):
    """Consume the original task and one fresh grant, on one caller thread.

    Caller supplies the already-chosen local session bus and private runtime
    directory, not a model-selected address. Stop and original task checks
    remain live through selection, capture, provider admission and input.
    No re-open or automatic retry. On any unknown release the private latch
    remains, and the result cannot report a successful goal.
    """
    if type(stop) is not Stop or type(grant) is not SelectedWindowGrant:
        raise PermissionError("original native task and consent required")
    try:
        admitted=not stop.is_set() and grant.claim(app,task)
    except Exception:admitted=False
    if not admitted:raise PermissionError("selected-window consent retired")
    # The exact revision has one original linked visual claim. Even a new
    # local grant cannot re-open devices for a previously claimed revision.
    try:
        with delegation._db(app) as (db,_path,_identity):
            if visual_progress.claimed_in(db,task):raise PermissionError("visual task already claimed")
    except (ValueError,OSError):
        raise PermissionError("unavailable original visual claim") from None

    cleanup_known=True
    uncertain=False
    offered=False
    readback_changed=model_done=False
    run_identity=None
    exact_link=(task.task_id,task.revision,task.project)
    def local_current():
        try:
            # Before run_linked installs its original running/owner
            # withdrawal predicate, separately check the exact task. After
            # the exact linked claim is observed, Stop already rechecks that
            # same current task and actual linked/marker/owner state. Do not
            # sample it a second time inside each native Surface/point check.
            return (not stop.is_set() and time.monotonic()<grant.deadline
                    and grant.present() is True
                    and (run_identity is not None or delegation.current(app,task)))
        except Exception:return False

    @contextmanager
    def provide():
        nonlocal cleanup_known,uncertain
        marker=QAPointerRelease(runtime)
        try:identity=marker.create()
        except Exception:
            cleanup_known=False
            raise
        source=portal=backend=raw=None
        def active():
            return local_current() and marker.current(identity)
        try:
            if not active():raise PermissionError("consent retired")
            source=GnomeScopedWindow(address=address,deadline=grant.deadline,current=active)
            if source.helper_version!=3:raise PermissionError("GNOME selected motion helper v3 required")
            # Actual OS consent first: no popup may become the selected actor.
            portal=OwnedPointerPortal(source)
            portal.prepare()
            if not active():raise PermissionError("consent withdrawn")
            code=secrets.token_hex(3).upper()
            source.request(code,pointer_check=True,pointer_motion=True)
            grant.show_code(code)
            while active() and not source.poll():time.sleep(.12)
            if not active():raise PermissionError("selection withdrawn")
            target=source.surface()
            if grant.target_allowed(target) is not True:
                raise PermissionError("selected actor outside original permission")
            grant.selected(target)
            if not active() or source.surface()!=target or grant.target_allowed(target) is not True:
                raise PermissionError("selection changed")
            backend=GnomeMotionBackend(source,portal,active,marker,identity)
            raw=backend.open()
            def unknown():
                nonlocal uncertain
                uncertain=True
            screen=BoundScreen(raw,target,active,True,active,
                               lambda:delegation.responsive(app,task),unknown)
            if not screen.current():raise PermissionError("selected actor changed")
            def model_factory(model_stop,bound,owner_check):
                if bound is not task or model_stop is not stop or not active():
                    raise PermissionError("original owner retired")
                model=grant.receiver.model(model_stop,bound,owner_check)
                # Worker never calls the thread-affine native source.
                # _FrameSendCheck separately requests that owning thread.
                model._page_witness=active
                return model
            yield screen,model_factory
        finally:
            # Local veto BEFORE release. A stop never prevents cleanup UP.
            stop.set()
            if raw is not None:raw.close()
            if backend is not None:
                try:backend.close()
                except Exception:cleanup_known=False
            else:
                if portal is not None:
                    try:
                        cleanup_known=portal.close() is True and (not portal.attempted or portal.release_ack)
                    except Exception:cleanup_known=False
                if source is not None:
                    try:source.close()
                    except Exception:cleanup_known=False
                if cleanup_known:
                    try:cleanup_known=marker.clear_owned(identity) is True
                    except Exception:cleanup_known=False
            if not cleanup_known:
                raise PermissionError("selected native release unknown")

    def private_review(frame,choice,allow_input,**kwargs):
        nonlocal offered,model_done
        if not local_current():return False
        # One exact primary click for this first capability, not any other
        # key, scroll, second press or arbitrary new scope. No fixed model
        # coordinates; the real current proposal passed original validation.
        if choice is not None and choice.get("action")=="click":
            if offered or not allow_input or grant.review(frame,choice) is not True:return False
            offered=True
            # Respect the selected actor capture minimum interval.
            until=time.monotonic()+.12
            while local_current() and time.monotonic()<until:
                time.sleep(min(.02,max(0.,until-time.monotonic())))
            return local_current()
        # Selection/operation permission is not human completion approval.
        # A trusted local observer may inspect original current new pixels,
        # but neither the model nor an application receipt claims user_verified.
        grant.review(frame,choice)
        if (choice is not None and choice.get("action")=="done"
                and readback_changed and local_current()):model_done=True
        return False

    def attached():
        nonlocal run_identity
        stamp=visual_progress.witness(app,app.path,project=task.project)
        if stamp.view is None or stamp.view.link!=exact_link or not local_current():
            raise PermissionError("original visual claim not observed")
        run_identity=(stamp.view.run,stamp.view.serial)

    def on_progress(stage):
        nonlocal readback_changed
        if stage=="waiting_after_observation":readback_changed=True
        return grant.progress is None or grant.progress(stage) is True

    try:
        status=run_linked(app,task,stop,provide,steps=2,allow_input=True,private_review=private_review,
                          on_progress=on_progress,startup=attached)
    except (Exception,KeyboardInterrupt):
        status="interrupted"
    finally:stop.set()
    receipts=();recorded_outcome=None
    try:
        stamp=visual_progress.witness(app,app.path,project=task.project)
        if (run_identity is not None and stamp.view is not None
                and stamp.view.link==exact_link and (stamp.view.run,stamp.view.serial)==run_identity):
            recorded_outcome=stamp.view.outcome
            receipts=tuple(row[5] for row in reversed(stamp.effects)
                           if row[:2]==run_identity and row[3:5]==exact_link[:2])
        else:
            status="interrupted";uncertain=uncertain or offered
    except Exception:
        status="interrupted";uncertain=uncertain or offered
    if not cleanup_known:status="release_unknown"
    if any(state not in ("submitted","not_sent") for state in receipts):uncertain=True
    if (status=="stopped" and recorded_outcome=="stopped" and cleanup_known
            and not uncertain and readback_changed and model_done
            and receipts in (("submitted",),("submitted","submitted"))):
        status="needs_user_verification"
    return SelectedWindowResult(task.task_id,task.revision,status,cleanup_known,uncertain,receipts,
                                readback_changed,model_done)
