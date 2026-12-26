"""Current actual ordinary DSH completion -> authenticated Desktop Client.
Private pairing files contain only signed local task metadata; no profile
secret, session ID, prompt, or provider request is supplied by the renderer.
"""
import hashlib,hmac,json,os,re,secrets,stat,time
from .official_desktop_link import _mac,_json,_pairs,_AcceptedOfficialSession
from . import task_history,delegation,dsh_project

def safe_title(value):
    return (type(value) is str and 0<len(value)<=160 and value.strip()==value
        and not re.search(r'[\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ud800-\udfff]|密码|口令|密钥|令牌|验证码|私钥|凭据|身份证|银行卡|password|secret|bearer|api[ _-]?key|token|https?:|file:|@|\b(?:sk|pk|ghp|gho|xox[baprs])-|[A-Za-z0-9_-]{16,}|\d{8,}',value,re.I) and not re.search(r'[\u200b-\u200f\u2060-\u206f\ufeff]|\b[A-Za-z][A-Za-z0-9+.-]{0,23}://|\b(?:ftp|sftp|ssh|smb|mailto|tel|data|webdav|vscode|chrome|edge|app|rdp):|\bwww\.|/(?:Users|home|tmp|etc|var|private|root|opt|Volumes|workspace|mnt|run|proc|sys|dev)(?:[/\\]|$)|[A-Za-z]:[/\\]|~[/\\]|\.\.?[/\\]|\\\\[^\s]+|(?:^|[\s(（\"：:])/(?:[^/\s，。！？)]+)',value,re.I))

def _read(path):
    try:
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            s=os.fstat(fd)
            if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_nlink!=1 or stat.S_IMODE(s.st_mode)!=0o600 or not 0<s.st_size<2048:return None
            raw=os.read(fd,2048)
            if len(raw)!=s.st_size:return None
            return json.loads(raw,object_pairs_hook=_pairs)
        finally:os.close(fd)
    except (OSError,ValueError,TypeError):return None

def ready(link):
    d=_read(link.root/'ordinary-navigation-ready.json')
    now=int(time.time()*1000)
    return (type(d) is dict and set(d)=={'kind','expiresAtMs','proof'} and d['kind']=='ordinary-navigation-ready'
        and type(d['expiresAtMs']) is int and now<d['expiresAtMs']<=now+4000
        and type(d['proof']) is str and hmac.compare_digest(d['proof'],_mac(link.secret,['kouwen-ordinary-navigation-ready-v1',link.root.name,d['expiresAtMs']])))

def current_locked(host):
    from .official_ordinary_link import OfficialOrdinaryLink
    from .dsh import DshGateway
    link=host.dsh;launch=host._official_nav_launch;task=host._dsh_task
    ticket=host._task_history_ticket;brief=host._native_text_brief;app=host.assistant
    if (type(link) is not OfficialOrdinaryLink or link.is_loopback_fixture or launch is None
        or launch[0] is not link or launch[1] is not link.process or launch[2] is not host._official_nav_profile
        or not launch[2].current() or host._closing or host._local_reply is not None or host._dsh_paused
        or host.phase!='done' or host._reply_source!='dsh_text_reply' or task is None
        or host._dsh_completed is not task or not host._task_matches(task)
        or type(ticket) is not task_history.Observation or ticket.task is not task or ticket.receiver!='deepseek'
        or brief is None or brief[0] is not task or brief[2]!=ticket.turn or brief[3][-1:]!=['reply']):return None
    try:
        pid=link.process.pid
        if pid<=1 or DshGateway._natural_leader_exited(link.process) or os.getpgid(pid)!=pid or os.getsid(pid)!=pid:return None
    except (OSError,RuntimeError,ValueError,TypeError):return None
    receipt=brief[1].official_session
    fact=link._navigation_completion
    if (type(receipt) is not _AcceptedOfficialSession or fact is None or fact[0] is not receipt
        or receipt.link is not link or receipt.fixture or receipt.observation is not ticket or not link.owns_accepted_session(receipt)
        or host._dsh_view is not receipt.owner or receipt.owner[0] is not app
        or receipt.owner[1:]!=(app.path,host.dsh_project,task.project_stamp)
        or not app._profile_file_current(app.path) or not delegation.text_current(app,task)
        or not dsh_project.matches(app.path,host.dsh_project,task.project_stamp)):return None
    a=task_history.official_session_association(app,host.dsh_project,epoch=ticket.epoch,
        task_id=task.task_id,revision=task.revision,turn=ticket.turn)
    if a is None or a.receiver!='deepseek' or a.status!='reply' or a.session_id!=receipt.session_id :return None
    return fact,ticket

def parallel_current_locked(host,payload):
    from .official_ordinary_link import OfficialOrdinaryLink
    from .dsh import DshGateway
    owner=host._independent_root;parent=host.dsh;launch=host._official_nav_launch
    if (owner is None or host._closing or type(parent) is not OfficialOrdinaryLink or parent.is_loopback_fixture
        or launch is None or launch[0] is not parent or launch[1] is not parent.process
        or launch[2] is not host._official_nav_profile or not launch[2].current()):return None
    lane=next((l for l in owner.parallel.lanes.values() if l.ticket is not None and
        (l.task.task_id,l.task.revision,l.ticket.turn)==(payload.get("taskId"),payload.get("revision"),payload.get("turn"))),None)
    if lane is None or lane.status!="completed" or not owner.parallel._context_current(lane):return None
    link=lane.link;receipt=lane.receipt;ticket=lane.ticket;fact=link._navigation_completion
    if (link._parent is not parent or type(receipt) is not _AcceptedOfficialSession or fact is None or fact[0] is not receipt
        or receipt.link is not link or receipt.fixture or receipt.observation is not ticket or not link.owns_accepted_session(receipt)
        or receipt.owner is not lane.owner or receipt.owner[0] is not host.assistant
        or receipt.owner[1:]!=(host.assistant.path,host.dsh_project,lane.task.project_stamp)):return None
    try:
        pid=parent.process.pid
        if pid<=1 or DshGateway._natural_leader_exited(parent.process) or os.getpgid(pid)!=pid or os.getsid(pid)!=pid:return None
    except (OSError,RuntimeError,ValueError,TypeError):return None
    a=task_history.official_session_association(host.assistant,host.dsh_project,epoch=ticket.epoch,
        task_id=lane.task.task_id,revision=lane.task.revision,turn=ticket.turn)
    if a is None or a.receiver!="deepseek" or a.status!="reply" or a.session_id!=receipt.session_id:return None
    return fact,ticket

def _title(link,receipt,title,path):
    d=_read(path)
    if (type(d) is dict and set(d)=={'kind','taskId','revision','requestId','title','proof'}
        and d['kind']=='ordinary-navigation-title' and (d['taskId'],d['revision'],d['requestId'])==(receipt.task_id,receipt.revision,receipt.request_id)
        and (d['title'] is None or type(d['title']) is str) and type(d['proof']) is str
        and hmac.compare_digest(d['proof'],_mac(link.secret,['kouwen-ordinary-navigation-title-v1',receipt.task_id,receipt.revision,receipt.request_id,d['title']]))):
        return d['title']
    return title

def parallel_view_locked(host,payload):
    result=parallel_current_locked(host,payload)
    if result is None:return None
    (receipt,title),ticket=result
    stem=hashlib.sha256(f"{receipt.task_id}:{receipt.revision}:{receipt.request_id}".encode()).hexdigest()[:16]
    title=_title(host.dsh,receipt,title,host.dsh.root/("ordinary-navigation-title-"+stem+".json"))
    if not safe_title(title):return None
    return dict(taskId=receipt.task_id,revision=receipt.revision,turn=ticket.turn,title=title,
        available=not host._workbench_pending and host.dsh.available() and ready(host.dsh))

def _selected(host,payload):
    v=view_locked(host);r=current_locked(host)
    if v is not None and r is not None and all(v[k]==payload[k] for k in ("taskId","revision","turn")):return v,r
    return parallel_view_locked(host,payload),parallel_current_locked(host,payload)

def view_locked(host):
    result=current_locked(host)
    if result is None:return None
    (receipt,title),ticket=result
    d=_read(host.dsh.root/'ordinary-navigation-title.json')
    if (type(d) is dict and set(d)=={'kind','taskId','revision','requestId','title','proof'}
        and d['kind']=='ordinary-navigation-title' and (d['taskId'],d['revision'],d['requestId'])==(receipt.task_id,receipt.revision,receipt.request_id)
        and (d['title'] is None or type(d['title']) is str) and type(d['proof']) is str
        and hmac.compare_digest(d['proof'],_mac(host.dsh.secret,['kouwen-ordinary-navigation-title-v1',receipt.task_id,receipt.revision,receipt.request_id,d['title']]))):
        title=d['title']
    if not safe_title(title):return None
    return dict(taskId=receipt.task_id,revision=receipt.revision,turn=ticket.turn,title=title,
        available=not host._workbench_pending and host.dsh.available() and ready(host.dsh))

def open_current(host,payload,focus):
    with host.lock:
        if (set(payload)!={'kind','taskId','revision','turn'} or type(payload['taskId']) is not str
            or type(payload['revision']) is not int or type(payload['turn']) is not int):return False
        v,r=_selected(host,payload);link=host.dsh
        if not v or not v['available'] or r is None or any(v[k]!=payload[k] for k in ('taskId','revision','turn')):return False
        fact,ticket=r;receipt=fact[0]
        host._workbench_pending=True
    nonce=secrets.token_hex(32);until=int(time.time()*1000)+7000
    grant=link.root/'ordinary-navigation-grant.json';res=link.root/('ordinary-navigation-result-'+nonce+'.json')
    owned=None
    g=dict(kind='ordinary-navigation-request',nonce=nonce,taskId=receipt.task_id,revision=receipt.revision,requestId=receipt.request_id,expiresAtMs=until)
    g['proof']=_mac(link.secret,['kouwen-ordinary-navigation-v1',nonce,receipt.task_id,receipt.revision,receipt.request_id,until])
    def current():
        with host.lock:
            _,x=_selected(host,payload)
            return x is not None and x[0] is fact and x[1] is ticket and host.dsh is link and host._workbench_pending
    try:
        if not current() or not ready(link):return False
        fd=os.open(grant,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        with os.fdopen(fd,'wb') as f:
            s=os.fstat(f.fileno());owned=(s.st_dev,s.st_ino);f.write(_json(g))
        deadline=time.monotonic()+7
        while time.monotonic()<deadline and current():
            d=_read(res)
            if type(d) is dict and set(d)=={'kind','nonce','status','proof'} and d['kind']=='ordinary-navigation-result' and d['nonce']==nonce and d['status'] in ('opened','not_admitted') and type(d['proof']) is str and hmac.compare_digest(d['proof'],_mac(link.secret,['kouwen-ordinary-navigation-result-v1',nonce,d['status']])):
                return d['status']=='opened' and current() and focus()
            time.sleep(.05)
        return False
    except (OSError,ValueError,TypeError):return False
    finally:
        if owned:
            try:
                s=grant.lstat()
                if (s.st_dev,s.st_ino)==owned:grant.unlink()
            except OSError:pass
            try:res.unlink(missing_ok=True)
            except OSError:pass
        with host.lock:host._workbench_pending=False
