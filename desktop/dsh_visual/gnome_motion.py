"""Selected-window relative pointer capability, not a desktop-wide selector.

Use only after the existing official pointer consent with explicit seat-wide
risk AND the same v3 Shell menu's actual selected-window motion approval.
The private same-source thread owns the portal lifetimes; no new consent,
task, model, capture or input channel. No default Platform installation.
"""
from .gnome_scoped import GnomeScopedWindow
from .native import ForegroundScreen
from desktop.native.linux_owned_pointer_portal import OwnedPointerPortal
from desktop.native.linux_qa_pointer_release import QAPointerRelease


class GnomeMotionBackend:
    requires_post_ready_veto = True
    requires_pointer_placement = True

    def __init__(self, source, portal, active, release, release_identity):
        if (type(source) is not GnomeScopedWindow or type(portal) is not OwnedPointerPortal
                or portal.source is not source or not getattr(source,"pointer_motion",False)
                or type(release) is not QAPointerRelease or not release.current(release_identity)
                or not callable(active) or active() is not True or not portal.ready()):
            raise PermissionError("Explicit selected-window motion scope required")
        self.source,self.portal,self.active=source,portal,active
        self.release,self.release_identity=release,release_identity
        self.closed=False
        self.target=self.surface()

    def surface(self):
        if self.closed or self.active() is not True or not self.release.current(self.release_identity):
            raise PermissionError("selected scope retired")
        target=self.source.surface()
        if hasattr(self,"target") and target!=self.target:
            raise PermissionError("selected target changed")
        return target

    def grab(self,target):
        if self.surface()!=target:raise PermissionError("selected target changed")
        return self.source.grab(target)

    def _position(self,target,point):
        try:
            if (self.surface()!=target or type(point) is not tuple or len(point)!=2
                    or any(type(n) is not int for n in point)
                    or not 0<=point[0]<target.width or not 0<=point[1]<target.height
                    or not self.portal.ready() or self.active() is not True):
                return None
            current=self.source.pointer_local()
            if current is None or self.surface()!=target:return None
            return current
        except Exception:return None

    def ready(self,target,point):
        # Ready for the independently receipted placement stage only. Exact
        # point equality is separately required just before the button.
        return self._position(target,point) is not None

    def positioned(self,target,point):
        current=self._position(target,point)
        return None if current is None else current==point

    def place_checked(self,target,point,mark_started):
        current=self._position(target,point)
        if current is None or current==point:return False
        dx,dy=point[0]-current[0],point[1]-current[1]
        # No more than the one motion inside this explicit source. If the
        # user moves or compositor does not land exactly, do not retry.
        return self.portal.move_once((dx,dy),
            lambda:self._position(target,point)==current and mark_started() is True)

    def send_checked(self,target,point,key,mark_started):
        if key is not None or self.positioned(target,point) is not True:return False
        return self.portal.click_once(
            lambda:self.positioned(target,point) is True and mark_started() is True)

    def send(self,*_):
        raise PermissionError("Requires exact original checked dispatch")

    def open(self):
        self.surface()
        return ForegroundScreen(self)

    def close(self):
        # Only the original same-thread owner may close the two authorities.
        # Keep the exclusive unknown-release latch unless both are confirmed.
        self.closed=True
        known=False
        try:
            known=self.portal.close() is True and (not self.portal.attempted or self.portal.release_ack)
        except Exception:pass
        try:
            self.source.close()
        except Exception:
            known=False
        if not known or not self.release.clear_owned(self.release_identity):
            raise PermissionError("Selected-device release unverified")
