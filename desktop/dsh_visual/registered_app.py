"""Native app-open counterpart to Freefall's original Line::Open.

Freefall a85dec96 clients/core/src/{lines,session}.rs has the native syntax
but open() is dry-run only in the Rust clients. Cua Driver MIT
18e31c4 platform-linux installed_apps.rs supplies the XDG catalog concept;
unlike its generic launch_app this adapter never accepts a path, arguments,
URL, folder, executable or new tool from the model. The OS's own registered
DesktopAppInfo performs the activation. A true return is a submitted request,
NOT proof a window opened. The existing task owner must review a newer frame.
"""
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import stat
import time
import unicodedata

from .freefall_native import NativeEffect

_ID=re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]*\.desktop\Z',re.ASCII)
_OPEN=re.compile(r'open "([A-Za-z0-9][A-Za-z0-9._-]*\.desktop)"\Z',re.ASCII)
_SENSITIVE=re.compile(r'keepass|1password|bitwarden|lastpass|passbolt|password|secrets?|credential|private key|wallet|banking|密码|口令|密钥|银行|支付|私密|kouwen|叩问',re.I)
_CATEGORY=re.compile(r'[A-Za-z][A-Za-z0-9-]*\Z',re.ASCII)

def _current(fn):
    try:return fn() is True
    except Exception:return False

def _text(s):
    return (type(s) is str and bool(s.strip()) and len(s.encode('utf-8'))<=512
        and all(not unicodedata.category(c).startswith('C') for c in s))

def _file_witness(filename):
    # OS-resolved registrations (including legitimate package symlinks) only.
    # Bind the actual regular file content/inode and owner; never expose the
    # filename, Exec line, or file bytes to the visual provider.
    path=Path(filename).resolve(strict=True)
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        st=os.fstat(fd)
        if (not stat.S_ISREG(st.st_mode) or st.st_uid not in (0,os.getuid())
                or st.st_mode&0o022 or not 0<st.st_size<=4*1024*1024):return None
        with os.fdopen(os.dup(fd),'rb') as f:hash_=hashlib.file_digest(f,'sha256').digest()
        end=os.fstat(fd)
        witness=lambda q:(q.st_dev,q.st_ino,q.st_size,q.st_mtime_ns,q.st_ctime_ns,q.st_uid,q.st_mode)
        if witness(st)!=witness(end):return None
        return (str(path),witness(st),hash_)
    finally:os.close(fd)

@dataclass(frozen=True,repr=False)
class _App:
    identity:str
    name:str
    categories:tuple
    witness:tuple

class RegisteredDesktopApps:
    """Per exact explicitly authorized local app goal, never a global scanner.

    Only visible registered user/system applications; local names/categories
    go to the existing authorized model only for this actual app goal.
    """
    def __init__(self,entries,lookup,*,current,excluded=(),launch_context=lambda:None):
        if not callable(lookup) or not callable(current) or not callable(launch_context) or not _current(current):raise PermissionError('app task not current')
        self._lookup=lookup;self._current=current;self._excluded=frozenset(excluded);self._context=launch_context;self._rows={}
        duplicates=set()
        for info in entries:
            if not _current(current):raise PermissionError('app task retired')
            row=self._read(info)
            if row is None:continue
            if row.identity in duplicates:continue
            if row.identity in self._rows:duplicates.add(row.identity);del self._rows[row.identity];continue
            self._rows[row.identity]=row
    def _read(self,info):
        try:
            if info is None or info.should_show() is not True or info.get_boolean('Terminal'):return None
            app,name=info.get_id(),info.get_display_name()
            if type(app) is not str or not _ID.fullmatch(app) or len(app)>255 or not _text(name):return None
            if app in self._excluded or app.removesuffix('.desktop') in self._excluded or _SENSITIVE.search(app+' '+name):return None
            categories=tuple(sorted(set(c for c in (info.get_categories() or '').split(';') if _CATEGORY.fullmatch(c) and len(c)<=64 and not _SENSITIVE.search(c))))
            # A single app entry's category text is not an unbounded freeform
            # instruction; only XDG category tokens are passed, no comments.
            witness=_file_witness(info.get_filename())
            return _App(app,name,categories,witness) if witness is not None else None
        except (OSError,TypeError,ValueError,AttributeError,UnicodeError):return None
    @classmethod
    def from_gio(cls,*,current,excluded=()):
        # Lazy: no enumeration, GUI, network or application during setup.
        from desktop.native.linux_window_portal_contract import _gi
        Gio,_=_gi()
        if not _current(current):raise PermissionError('app task retired')
        return cls((a for a in Gio.AppInfo.get_all() if isinstance(a,Gio.DesktopAppInfo)),
            Gio.DesktopAppInfo.new,current=current,excluded=excluded,launch_context=lambda:_desktop_launch_context(Gio))
    def choices(self):
        if not _current(self._current):return ()
        return tuple({'id':r.identity,'name':r.name,'categories':list(r.categories)} for r in sorted(self._rows.values(),key=lambda r:r.identity))
    def _prepare(self,command):
        if not _current(self._current):return None,'owner_changed'
        m=_OPEN.fullmatch(command) if type(command) is str else None
        if m is None or (selected:=self._rows.get(m[1])) is None:return None,'app_selection_unavailable'
        try:app=self._lookup(selected.identity)
        except Exception:return None,'app_registration_changed'
        if self._read(app)!=selected:return None,'app_registration_changed'
        return app,'none'
    def submit(self,frame,command,*,review,current,effect_gate):
        # Exactly the original Task's durable input/effect ledger, owner ACK
        # and Stop fence. The registered app request doesn't target a masked
        # keyboard window or screen pixel; actual local app identity is its
        # independent predispatch review. Re-read registration before gate.
        def refused(reason):return NativeEffect('not_sent',reason=reason,review_pts_ns=frame.pts_ns)
        if not _current(current):return refused('owner_changed')
        app,reason=self._prepare(command)
        if app is None:return refused(reason)
        if not _current(lambda:review(command)) or not _current(current):return refused('root_review_denied')
        app,reason=self._prepare(command)
        if app is None:return refused(reason)
        # Prepare native launch environment BEFORE the final owner aperture.
        try:context=self._context()
        except Exception:return refused('app_registration_changed')
        finish=None;attempted=False;state='not_sent';after=0
        reason='receipt_reserve_denied'
        try:
            finish=effect_gate.reserve()
            if not callable(finish):return refused(reason)
            reason='receipt_gate_denied'
            with effect_gate() as admitted:
                if admitted is True and _current(current) and _current(self._current):
                    reason='owner_ack_denied'
                    if finish.owner_confirm() is True and finish.owner_current() is True:
                        # The sole native launch invocation. No args/URIs/files,
                        # no shell, no alternate executable, no retry. An
                        # exception after the API call starts is unknown.
                        attempted=True
                        state='unknown';reason='app_launch_unconfirmed'
                        if app.launch([],context) is True:
                            state='submitted';after=time.monotonic_ns()
        except Exception:
            if attempted:state='unknown';reason='app_launch_unconfirmed'
        finally:
            if callable(finish):
                try:finish(state)
                except Exception:
                    # A durable intent remains; do not lose ambiguous effect.
                    if attempted:state='unknown';reason='app_launch_unconfirmed'
        if state=='submitted':return NativeEffect('submitted',after_pts_ns=after)
        if state=='unknown':return NativeEffect('unknown',reason=reason)
        return refused(reason)

def _desktop_launch_context(Gio):
    # A normal registered app must not inherit the private Root/DSH bridge
    # environment or arbitrary provider credentials. The OS application
    # launch context retains only conventional local desktop/locale settings;
    # no separately copied environment values, API key or elevated process.
    keep=frozenset(('HOME','USER','LOGNAME','SHELL','PATH','DISPLAY','WAYLAND_DISPLAY','XAUTHORITY',
        'DBUS_SESSION_BUS_ADDRESS','XDG_RUNTIME_DIR','XDG_SESSION_TYPE','XDG_CURRENT_DESKTOP',
        'XDG_SESSION_DESKTOP','DESKTOP_SESSION','XDG_DATA_HOME','XDG_DATA_DIRS','XDG_CONFIG_HOME',
        'XDG_CONFIG_DIRS','XDG_CACHE_HOME','XDG_STATE_HOME','LANG','LANGUAGE','GTK_IM_MODULE',
        'QT_IM_MODULE','XMODIFIERS','GDK_BACKEND','QT_QPA_PLATFORM'))
    context=Gio.AppLaunchContext()
    for item in context.get_environment():
        key=item.partition('=')[0]
        if key not in keep and not re.fullmatch(r'LC_[A-Z_]+',key):context.unsetenv(key)
    return context


def is_app_open(command):
    # Route only the original native open verb to this restricted local
    # capability; malformed open is a known not-sent, never a shell command.
    return type(command) is str and command.split()[:1]==['open']


def valid_app_choices(rows):
    # Exact public-to-the-authorized-model projection only. No Exec/filename,
    # running process, window title, argument, URI, or arbitrary text fields.
    if type(rows) is not tuple:return False
    seen=set()
    for row in rows:
        if type(row) is not dict or set(row)!={'id','name','categories'}:return False
        i,name,c=row['id'],row['name'],row['categories']
        if (type(i) is not str or len(i)>255 or not _ID.fullmatch(i) or i in seen or not _text(name)
                or _SENSITIVE.search(i+' '+name) or type(c) is not list
                or any(type(x) is not str or len(x)>64 or not _CATEGORY.fullmatch(x) or _SENSITIVE.search(x) for x in c)
                or c!=sorted(set(c))):return False
        seen.add(i)
    return True
