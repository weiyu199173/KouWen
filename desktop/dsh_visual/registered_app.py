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
    def __init__(self,entries,lookup,*,current,excluded=(),existing_only=False,original_portal=False,default_app=None):
        if (not callable(lookup) or not callable(current) or type(existing_only) is not bool
                or type(original_portal) is not bool or original_portal and existing_only
                or default_app is not None and not callable(default_app) or not _current(current)):
            raise PermissionError('app task not current')
        self._lookup=lookup;self._current=current;self._excluded=frozenset(excluded);self._existing_only=existing_only;self._rows={}
        self.original_portal=original_portal;self._default_app=default_app
        self._last_target=None;self._last_mode='none'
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
            if app in self._excluded or app.removesuffix('.desktop') in self._excluded or not self.original_portal and _SENSITIVE.search(app+' '+name):return None
            categories=tuple(sorted(set(c for c in (info.get_categories() or '').split(';') if _CATEGORY.fullmatch(c) and len(c)<=64 and (self.original_portal or not _SENSITIVE.search(c)))))
            # A single app entry's category text is not an unbounded freeform
            # instruction; only XDG category tokens are passed, no comments.
            witness=_file_witness(info.get_filename())
            return _App(app,name,categories,witness) if witness is not None else None
        except (OSError,TypeError,ValueError,AttributeError,UnicodeError):return None
    @classmethod
    def from_gio(cls,*,current,excluded=(),existing_only=False,original_portal=False):
        # Lazy: no enumeration, GUI, network or application during setup.
        from desktop.native.linux_window_portal_contract import _gi
        Gio,_=_gi()
        if not _current(current):raise PermissionError('app task retired')
        def default_app(role):
            # These are standard XDG application roles, never a hardcoded
            # executable, URL, selected vendor, command or launch script.
            # Actual desktop default registration decides the app.
            kind={"webbrowser":"text/html","email":"x-scheme-handler/mailto",
                "filemanager":"inode/directory","texteditor":"text/plain"}.get(role)
            return Gio.AppInfo.get_default_for_type(kind,False) if kind else None
        return cls((a for a in Gio.AppInfo.get_all() if isinstance(a,Gio.DesktopAppInfo)),
            Gio.DesktopAppInfo.new,current=current,excluded=excluded,existing_only=existing_only,
            original_portal=original_portal,default_app=default_app if original_portal else None)
    def choices(self):
        # Original Portal uses its local app resolver only. It does not send
        # a software inventory to the model or reuse the protected JSON wire.
        if self.original_portal or not _current(self._current):return ()
        return tuple({'id':r.identity,'name':r.name,'categories':list(r.categories)} for r in sorted(self._rows.values(),key=lambda r:r.identity))
    def resolve_original(self,name):
        # Local Linux counterpart of the original Freefall open command.
        # Resolve true registered app names/IDs or a standard OS app role;
        # ambiguity does not guess a vendor or an executable.
        if not self.original_portal or not _current(self._current) or not _text(name):return None
        text=unicodedata.normalize('NFKC',name).strip().casefold()
        if '/' in text or '\\' in text or ':' in text:return None
        def norm(s):return unicodedata.normalize('NFKC',s).casefold()
        exact=[r.identity for r in self._rows.values() if text in (norm(r.identity),norm(r.identity.removesuffix('.desktop')),norm(r.name))]
        if exact:return exact[0] if len(exact)==1 else None
        # Standard desktop categories with natural role labels (not any
        # particular installed app). Resolve to the actual system default.
        roles={'browser':'webbrowser','web browser':'webbrowser','webbrowser':'webbrowser','浏览器':'webbrowser',
               'email':'email','mail':'email','邮件':'email','file manager':'filemanager','filemanager':'filemanager','文件管理器':'filemanager',
               'text editor':'texteditor','texteditor':'texteditor','文本编辑器':'texteditor'}
        role=roles.get(text)
        if role is not None and callable(self._default_app):
            try:
                row=self._read(self._default_app(role))
                if row is not None and self._rows.get(row.identity)==row:return row.identity
            except Exception:pass
        # Exact XDG category or one unambiguous word in actual display name.
        if not re.fullmatch(r'[\w -]+',text):return None
        candidates=[r.identity for r in self._rows.values() if text in tuple(norm(x) for x in r.categories)
            or role is not None and role in tuple(norm(x) for x in r.categories)
            or text in re.findall(r'[\w-]+',norm(r.name))]
        return candidates[0] if len(candidates)==1 else None

    def _prepare(self,command):
        if not _current(self._current):return None,'owner_changed'
        m=_OPEN.fullmatch(command) if type(command) is str else None
        if m is None or (selected:=self._rows.get(m[1])) is None:return None,'app_selection_unavailable'
        try:app=self._lookup(selected.identity)
        except Exception:return None,'app_registration_changed'
        if self._read(app)!=selected:return None,'app_registration_changed'
        return app,'none'
    def last_mode(self):return self._last_mode
    def focus_readback(self,activation,post):
        # Independent current Shell association for exactly the selected ID,
        # at the same protection epoch as the new protected producer image.
        if self._last_target is None or not _current(self._current):return None
        try:
            i,digest=self._last_target
            row=activation.app_state(i,digest,prepare=False)
            if type(row) is not dict or row['state']=='unavailable' or row['epoch']!=post.epoch:return None
            return row['state']=='focused'
        except Exception:return None

    def submit_portal(self,frame,command,*,review,current,effect_gate):
        """Actual registered OS app launch for the original Portal-only Drive.

        No Shell AppApply, fake window focus, secondary consent or external
        command. A successful Gio invocation is submitted, not goal verified.
        """
        def refused(reason):return NativeEffect('not_sent',reason=reason,review_pts_ns=frame.pts_ns)
        self._last_mode='none'
        if not self.original_portal or self._existing_only or not _current(current):return refused('owner_changed')
        app,reason=self._prepare(command)
        if app is None:return refused(reason)
        if not _current(lambda:review(command)) or not _current(current):return refused('root_review_denied')
        app,reason=self._prepare(command)
        if app is None:return refused(reason)
        finish=None;attempted=False;state='not_sent';after=0;reason='receipt_reserve_denied'
        try:
            finish=effect_gate.reserve()
            if not callable(finish):return refused(reason)
            reason='receipt_gate_denied'
            with effect_gate() as admitted:
                if admitted is True and _current(current) and _current(self._current):
                    reason='owner_ack_denied';before=time.monotonic_ns()
                    if finish.owner_confirm() is True and finish.owner_current() is True:
                        get_deadline=getattr(finish,'owner_deadline_ns',None)
                        deadline=get_deadline() if callable(get_deadline) else before+20_000_000
                        if _current(current) and time.monotonic_ns()<deadline:
                            # Exact registered DesktopAppInfo only, no file,
                            # URI, argv, path, shell or model-declared command.
                            attempted=True;state='unknown';reason='app_launch_unconfirmed'
                            if app.launch([],None) is True:
                                state='submitted';after=time.monotonic_ns();self._last_mode='registered_launch'
        except Exception:
            if attempted:state='unknown';reason='app_launch_unconfirmed'
        finally:
            if callable(finish):
                try:finish(state)
                except Exception:
                    if attempted:state='unknown';reason='app_launch_unconfirmed'
        if state=='submitted':return NativeEffect('submitted',after_pts_ns=after)
        if state=='unknown':return NativeEffect('unknown',reason=reason)
        return refused(reason)

    def submit_original_portal(self,frame,command,*,review,current,owner_confirm):
        """Original Portal app launch uses the exact real Gio registered
        desktop entry and current owner. No action journal, retry or Shell
        AppApply. A returned launch is submitted, never visual completion.
        """
        def refused(reason):return NativeEffect('not_sent',reason=reason,review_pts_ns=frame.pts_ns)
        self._last_mode='none'
        if not self.original_portal or self._existing_only or not callable(owner_confirm) or not _current(current):return refused('owner_changed')
        app,reason=self._prepare(command)
        if app is None:return refused(reason)
        if not _current(lambda:review(command)) or not _current(current):return refused('root_review_denied')
        app,reason=self._prepare(command)
        if app is None:return refused(reason)
        attempted=False
        try:
            if not _current(current) or not _current(self._current):return refused('owner_changed')
            deadline=time.monotonic_ns()+20_000_000
            if owner_confirm() is not True or not _current(current) or not _current(self._current) or time.monotonic_ns()>=deadline:
                return refused('owner_ack_denied')
            # True is Gio's native launch acknowledgment, not completion.
            attempted=True
            if app.launch([],None) is True:
                self._last_mode='registered_launch'
                return NativeEffect('submitted',after_pts_ns=time.monotonic_ns())
        except Exception:
            if not attempted:return refused('owner_changed')
        return NativeEffect('unknown',reason='app_launch_unconfirmed')

    def submit(self,frame,command,*,review,current,effect_gate,activation):
        # Original task's durable receipt/physical owner ACK. First require the
        # real GNOME registration+current window query; v5 can't prove whether
        # the app exists, so never fall back to blind Gio.launch.
        def refused(reason):return NativeEffect('not_sent',reason=reason,review_pts_ns=frame.pts_ns)
        self._last_mode='none'
        if self.original_portal or not _current(current):return refused('owner_changed')
        if not _current(getattr(activation,'app_launch_supported',None)):return refused('app_window_unavailable')
        app,reason=self._prepare(command)
        if app is None:return refused(reason)
        if not _current(lambda:review(command)) or not _current(current):return refused('root_review_denied')
        app,reason=self._prepare(command)
        if app is None:return refused(reason)
        selected=self._rows[_OPEN.fullmatch(command)[1]]
        self._last_target=selected.identity,selected.witness[2].hex()
        try:
            plan=activation.app_state(*self._last_target,prepare=True)
            if (type(plan) is not dict or plan['state'] not in ('focused','existing','absent')
                or self._existing_only and plan['state']=='absent'):
                return refused('app_window_unavailable')
            if plan['state']=='focused':return refused('app_already_focused')
            token=plan['token']
            if type(token) is not str or not re.fullmatch(r'[0-9a-f]{32}',token):return refused('app_window_unavailable')
            expected='submitted_existing' if plan['state']=='existing' else 'submitted_launch'
        except Exception:return refused('app_window_unavailable')
        finish=None;attempted=False;state='not_sent';after=0
        reason='receipt_reserve_denied'
        try:
            finish=effect_gate.reserve()
            if not callable(finish):return refused(reason)
            reason='receipt_gate_denied'
            with effect_gate() as admitted:
                if admitted is True and _current(current) and _current(self._current):
                    reason='owner_ack_denied'
                    before=time.monotonic_ns()
                    if finish.owner_confirm() is True and finish.owner_current() is True:
                        # Actual exact original short authority aperture where
                        # available; an older fixture gets a narrower bound.
                        get_deadline=getattr(finish,'owner_deadline_ns',None)
                        deadline=get_deadline() if callable(get_deadline) else before+20_000_000
                        attempted=True;state='unknown';reason='app_launch_unconfirmed'
                        answer=activation.app_apply(token,deadline)
                        if answer==expected:
                            state='submitted';after=time.monotonic_ns()
                            self._last_mode='registered_existing' if expected=='submitted_existing' else 'registered_launch'
                        elif answer=='not_sent':
                            state='not_sent';reason='app_activation_not_sent'
        except Exception:
            if attempted:state='unknown';reason='app_launch_unconfirmed'
        finally:
            if callable(finish):
                try:finish(state)
                except Exception:
                    if attempted:state='unknown';reason='app_launch_unconfirmed'
        if state=='submitted':return NativeEffect('submitted',after_pts_ns=after)
        if state=='unknown':return NativeEffect('unknown',reason=reason)
        return refused(reason)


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
