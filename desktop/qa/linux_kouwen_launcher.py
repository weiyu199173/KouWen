"""User-owned Linux menu entry for the *existing* ordinary launcher.

Only writes its two explicitly requested files, or reads local fixed metadata.
Never starts DSH, a device, a task, or a system permission editor.
"""
from __future__ import annotations
import argparse
from dataclasses import dataclass,asdict
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import sys
import tempfile

APP_ID="io.github.weiyu199173.KouWen"
LAUNCH_MODULE="desktop.qa.native_official_companion_text"
_SCOPE=re.compile(r"app-(?:gnome-)?"+re.escape(APP_ID)+r"-[A-Za-z0-9]+\.scope")
UBUNTU_GUIDE="https://documentation.ubuntu.com/release-notes/24.04/"
_BOOL_ARGS=frozenset(("--confirmed-ordinary","--confirmed-ordinary-chat","--confirmed-independent-root",
    "--existing-official-app-normally-exited","--enable-computer-control","--remember-desktop-permission",
    "--enable-ordinary-voice","--enable-root-clarification-read-aloud","--confirmed-independent-web",
    "--enable-independent-schedule","--confirmed-ordinary-local-memory","--ordinary-voice-diagnostics"))
_VALUE_ARGS=frozenset(("--appimage","--official-desktop-version","--official-dsh-home","--existing-memory-state",
    "--ordinary-workspace","--ordinary-preset","--original-freefall-source","--original-freefall-deps",
    "--original-freefall-desktop-policy","--original-freefall-decider","--original-freefall-early","--desktop-worker","--desktop-worker-sha256",
    "--orb-renderer","--three-archive","--orb-quality","--orb-input-region"))
_PATH_ARGS=frozenset(("--appimage","--official-dsh-home","--existing-memory-state","--ordinary-workspace",
    "--original-freefall-source","--original-freefall-deps","--desktop-worker","--three-archive"))


def paths(home=None):
    home=Path.home() if home is None else Path(home)
    return home/".local/bin/kouwen-launch",home/".local/share/applications"/(APP_ID+".desktop")


def _absolute(value):
    p=Path(value)
    if not p.is_absolute():raise ValueError("Only explicit absolute paths are accepted.")
    if any(ord(c)<32 or ord(c)==127 for c in str(p)):raise ValueError("Control characters are not allowed in launcher paths.")
    return p


def _parse_formal(argv):
    """The existing ordinary CLI remains authoritative; do not persist one-shot
    legacy release, automatic submit, or any command other than that module."""
    values={};i=0
    while i<len(argv):
        arg=argv[i];i+=1
        if arg in values:raise ValueError("Duplicate launcher option.")
        if arg in _BOOL_ARGS:values[arg]=True;continue
        if arg not in _VALUE_ARGS or i>=len(argv) or argv[i].startswith("--"):
            raise ValueError("Unrecognized or nonordinary launcher option.")
        value=argv[i];i+=1
        if not value or any(ord(c)<32 or ord(c)==127 for c in value):raise ValueError("Invalid launcher option value.")
        if arg in _PATH_ARGS:_absolute(value)
        values[arg]=value
    ordinary=sum(k in values for k in ("--confirmed-ordinary","--confirmed-ordinary-chat"))
    if (ordinary!=1 or values.get("--official-desktop-version")!="0.4.0-rc.1" or
            not all(v in values for v in ("--appimage","--official-dsh-home","--existing-memory-state",
                "--confirmed-independent-root","--existing-official-app-normally-exited"))):
        raise ValueError("Use the existing selected rc.1 ordinary/independent root with explicit normal exit of the old application.")
    if "--remember-desktop-permission" in values and "--enable-computer-control" not in values:
        raise ValueError("Remembered permission requires the original desktop control selection.")
    if "--enable-computer-control" in values:
        if not all(k in values for k in ("--original-freefall-source","--original-freefall-deps","--desktop-worker","--desktop-worker-sha256")):
            raise ValueError("Use the actual locked original Freefall source, dependencies and worker.")
        if values.get("--original-freefall-desktop-policy") not in ("portal-original","gnome-protected"):
            raise ValueError("Explicit original desktop view required: portal-original (full shared screen to configured model, possibly sensitive) or gnome-protected (optional previous protection).")
        if not re.fullmatch(r"[0-9a-f]{64}",values["--desktop-worker-sha256"]):
            raise ValueError("Exact native worker SHA256 required.")
    elif "--original-freefall-desktop-policy" in values:
        raise ValueError("Original desktop view requires the actual original computer control entry.")
    return values


def render(python,checkout,argv,home=None):
    python=_absolute(python);checkout=_absolute(checkout)
    _parse_formal(tuple(argv))
    wrapper,entry=paths(home);wrapper=_absolute(wrapper);entry=_absolute(entry)
    # Quote the real path for Desktop Entry and shell independently. Refuse
    # ambiguous desktop-entry metacharacters rather than interpreting them.
    if any(c in str(wrapper) for c in ('"','\\','`','$','%')):
        raise ValueError("Unsupported characters in the desktop launcher path.")
    script=("#!/bin/sh\nset -eu\n"
            "# Use only after the existing official app has normally exited.\n"
            "cd "+shlex.quote(str(checkout))+"\nexec "+shlex.join([str(python),"-B","-m",LAUNCH_MODULE,
                "--desktop-entry-launch",*argv])+"\n").encode()
    desktop=("[Desktop Entry]\nType=Application\nName=虚空叩问\n"
             'Exec="'+str(wrapper)+'"\nTerminal=false\nDBusActivatable=false\nCategories=Utility;\n').encode()
    return (wrapper,script,0o700),(entry,desktop,0o644)


def _target_safe(path,body,mode):
    try:st=path.lstat()
    except FileNotFoundError:return False
    if (not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or
            stat.S_IMODE(st.st_mode)!=mode or st.st_size!=len(body) or path.read_bytes()!=body):
        raise FileExistsError("Existing launcher differs; review it rather than overwriting it.")
    return True


def create_user_entry(python,checkout,argv,*,home=None):
    # AppArmor policy, privileged commands and any actual startup are absent.
    python=_absolute(python);checkout=_absolute(checkout)
    if not python.is_file() or not os.access(python,os.X_OK) or not (checkout/"desktop/qa/native_official_companion_text.py").is_file():
        raise ValueError("Existing trusted Python and complete KouWen checkout are required.")
    specs=render(python,checkout,argv,home)
    # Validate every existing home-relative component before creating a new
    # directory. Never follow a redirected .local/bin/applications path.
    home=Path.home() if home is None else _absolute(home)
    h=home.lstat()
    if home.resolve()!=home or not stat.S_ISDIR(h.st_mode) or h.st_uid!=os.getuid() or h.st_mode&0o022:
        raise PermissionError("Use the canonical user-owned home.")
    for path,body,mode in specs:
        current=home
        for part in path.parent.relative_to(home).parts:
            current=current/part
            try:st=current.lstat()
            except FileNotFoundError:
                current.mkdir(mode=0o700);st=current.lstat()
            if not stat.S_ISDIR(st.st_mode) or st.st_uid!=os.getuid() or st.st_mode&0o022:
                raise PermissionError("Use the actual safe user-owned launcher directory.")
        _target_safe(path,body,mode)
    made=[]
    try:
        for path,body,mode in specs:
            if _target_safe(path,body,mode):continue
            fd,tmp=tempfile.mkstemp(prefix=".kouwen-launch-",dir=path.parent)
            try:
                with os.fdopen(fd,"wb") as f:
                    os.fchmod(f.fileno(),mode);f.write(body);f.flush();os.fsync(f.fileno())
                # Publish only the complete file, and only if still absent.
                os.link(tmp,path,follow_symlinks=False);made.append(path)
            finally:os.unlink(tmp)
        return {"launcher_ready":True,"desktop_entry_ready":True}
    except BaseException:
        # Remove only the regular file this call created if it still belongs
        # to this exact call's output. Never remove a replaced or old file.
        for path,body,mode in specs:
            if path in made:
                try:
                    if _target_safe(path,body,mode):path.unlink()
                except (ValueError,OSError):pass
        raise


@dataclass(frozen=True)
class DesktopIdentity:
    kouwen_app_scope:bool=False
    cgroup_match:bool=False
    desktop_entry:bool=False
    own_apparmor_profile:bool=False
    @property
    def ready(self):return self.kouwen_app_scope and self.cgroup_match and self.desktop_entry


def desktop_identity(pid=None,*,run=subprocess.check_output):
    # Same fixed ID/cgroup rules as native Portal restore; no args/env or data
    # from any process, no screen/portal connection and no raw metadata output.
    pid=os.getpid() if pid is None else pid
    try:
        proc=Path("/proc")/str(int(pid))
        if pid<=0 or proc.stat().st_uid!=os.getuid():return DesktopIdentity()
        wrapper,entry=paths();st=entry.lstat()
        valid_entry=stat.S_ISREG(st.st_mode) and st.st_uid==os.getuid() and not st.st_mode&0o022
        svc="org.freedesktop.systemd1"
        obj=shlex.split(run(["busctl","--user","call",svc,"/org/freedesktop/systemd1",svc+".Manager","GetUnitByPID","u",str(pid)],
            text=True,timeout=3,stderr=subprocess.DEVNULL))[1]
        unit=shlex.split(run(["busctl","--user","get-property",svc,obj,svc+".Unit","Id"],
            text=True,timeout=3,stderr=subprocess.DEVNULL))[1]
        match=any(line.rsplit("/",1)[-1]==unit for line in (proc/"cgroup").read_text().splitlines())
        try:profile=(proc/"attr/current").read_text().strip().rstrip("\0")=="kouwen-launch (unconfined)"
        except OSError:profile=False
        return DesktopIdentity(bool(_SCOPE.fullmatch(unit)),match,bool(valid_entry),profile)
    except (OSError,ValueError,IndexError,subprocess.SubprocessError):return DesktopIdentity()


def _read(path):
    try:return Path(path).read_text()
    except OSError:return ""


def _ubuntu_restrict_active(read=_read):
    distro=re.search(r'^ID=(?:"ubuntu"|ubuntu)$',read("/etc/os-release"),re.MULTILINE)
    return bool(distro and read("/proc/sys/kernel/apparmor_restrict_unprivileged_userns").strip()=="1")


def _system_program(name):
    for d in ("/usr/bin","/bin"):
        p=Path(d)/name
        try:
            st=p.stat()
            if stat.S_ISREG(st.st_mode) and st.st_uid==0 and not st.st_mode&0o022 and os.access(p,os.X_OK):return str(p)
        except OSError:pass
    return None


def user_namespace_probe(*,run=None):
    """The exact existing unshare -Ur true gate under the actual app context.

    Keep the distribution's normal PATH and check=True behavior; this helper
    only classifies the existing refusal, never substitutes another sandbox.
    """
    run=subprocess.run if run is None else run
    try:
        run(["unshare","-Ur","true"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=5)
        return "ready"
    except FileNotFoundError:return "missing"
    except subprocess.TimeoutExpired:return "timeout"
    except subprocess.CalledProcessError:return "failed"
    except (OSError,subprocess.SubprocessError):return "unavailable"


def namespace_failure_message(reason,*,read=_read,identity=desktop_identity):
    base="当前普通用户的用户命名空间检查未通过；请核对官方应用的沙箱支持，不要禁用沙箱。"
    if reason=="missing":return base+" 缺少系统正常提供的 unshare 或 true，请核对本机系统依赖。"
    if reason=="timeout":return base+" 本机检查未及时返回。"
    if reason=="failed" and _ubuntu_restrict_active(read):
        if identity().ready:
            return (base+" 本次真实叩问桌面入口的检查失败，Ubuntu 的 AppArmor user namespace 限制已启用。"
                "请先核对本次系统拒绝记录；仅确认为该限制时，由本人/系统管理员按 Ubuntu 官方应用专属配置选项审阅和授权。"
                "不改变全局限制、不禁用 DSH 沙箱。Ubuntu 官方说明："+UBUNTU_GUIDE)
        return base+" Ubuntu 的限制已启用，但当前进程尚未核实为叩问自身桌面身份；请从真正的叩问应用菜单启动，不借浏览器或 DSH 身份。"
    return base


def show_startup_failure(message):
    """A visible, fixed failure, only at the opt-in actual GUI entry."""
    if not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")):return
    try:
        import gi
        gi.require_version("Gtk","3.0")
        from gi.repository import Gtk
        ready=Gtk.init_check(None)
        if bool(ready[0] if isinstance(ready,tuple) else ready):
            dialog=Gtk.MessageDialog(message_type=Gtk.MessageType.ERROR,buttons=Gtk.ButtonsType.CLOSE,text="叩问启动未完成")
            dialog.format_secondary_text(message)
            dialog.run();dialog.destroy();return
    except Exception:pass
    # Optional normal system notification; never install or launch another app.
    notify=_system_program("notify-send")
    if notify:
        try:subprocess.run([notify,"叩问启动未完成",message],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=3)
        except (OSError,subprocess.SubprocessError):pass


def main():
    p=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--create-user-entry",action="store_true",help="Create the two user-owned files without replacing existing different files; does not launch.")
    mode.add_argument("--check",action="store_true",help="Read content-free own-user systemd desktop identity after actual menu launch.")
    p.add_argument("--python",type=Path);p.add_argument("--checkout",type=Path)
    p.add_argument("--pid",type=int,help="Actual known KouWen PID; default is this process, not the future launcher.")
    p.add_argument("launcher_args",nargs=argparse.REMAINDER)
    args=p.parse_args()
    if sys.platform!="linux":p.error("Linux only")
    if args.check:
        if args.python is not None or args.checkout is not None or args.launcher_args:p.error("Check never accepts launch arguments.")
        result=desktop_identity(args.pid);print(json.dumps(asdict(result),separators=(",",":")));return 0 if result.ready else 2
    if os.geteuid()==0:p.error("User launcher generation must run as the ordinary desktop owner, not an administrator.")
    if args.python is None or args.checkout is None or args.pid is not None:p.error("Explicit existing Python and checkout required.")
    launch=args.launcher_args[1:] if args.launcher_args[:1]==["--"] else args.launcher_args
    try:result=create_user_entry(args.python,args.checkout,launch)
    except (ValueError,OSError) as exc:
        # Do not print filenames or argv (could include private profile paths).
        print("未创建/替换叩问启动项；请核对已选正式参数及本人拥有的现有文件。",file=sys.stderr);return 2
    print(json.dumps(result,separators=(",",":")));return 0


if __name__=="__main__":raise SystemExit(main())
