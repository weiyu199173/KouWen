"""Real Host/Assistant to pet.js using an in-memory Handler and a virtual DOM.

Run: python3 -B -m desktop.pet.tests.check_local_reply_bubble
No audio model, sound device, network connection, user profile or browser.
"""
from email.message import Message
from io import BytesIO
import json
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic, sleep
from types import SimpleNamespace

from desktop.assistant import Assistant
from desktop.host import Handler, Host, MockTextFixture


ROOT = Path(__file__).resolve().parents[1] / "web"
ANSWER = "折光测试：北门开放。"
PREVIEW = "在系统编辑器写未保存草稿：虚构手动审批。"

# Node reads the real page and projects snapshots into a deliberately small DOM.
NODE = r"""
const [dir]=process.argv.slice(1);
const {readFileSync}=require('node:fs'), {join}=require('node:path'), vm=require('node:vm');
const {strict:assert}=require('node:assert');
const {snapshots}=JSON.parse(readFileSync(0,'utf8'));
const els=new Map(),commands=[];
let doc;
function node(id,attrs=''){
  return {id,hidden:/\s+hidden(?:\s|>|$)/.test(attrs),textContent:'',value:'',style:{items:{},getPropertyValue(k){return this.items[k]||''},setProperty(k,v){this.items[k]=v}},
    dataset:{},getAttribute(){return null},setAttribute(){},contains(){return false},
    querySelector(){return {textContent:''}},querySelectorAll(){return []},
    focus(){doc.activeElement=this},addEventListener(){},scrollIntoView(){}};
}
for(const m of readFileSync(join(dir,'index.html'),'utf8').matchAll(/<([A-Za-z][\w.-]*)\b([^>]*?\sid="([^"]+)"[^>]*)>/g))
  els.set(m[3],node(m[3],m[2]));
const el=id=>{assert.ok(els.has(id),id);return els.get(id)};
doc={body:node('body'),getElementById:el,activeElement:null,hidden:false,hasFocus:()=>true,addEventListener(){}};
const win={addEventListener(){},dispatchEvent(e){if(e.type==='xukong-command')commands.push(e);return false}};
vm.runInNewContext(readFileSync(join(dir,'pet.js'),'utf8'),{
    document:doc,window:win,CSS:{supports:()=>true},sessionStorage:{getItem(){return null}},
    matchMedia:()=>({matches:false,addEventListener(){}}),MutationObserver:class{observe(){}},
    performance:{now:()=>100},innerWidth:680,innerHeight:525,Event:class{constructor(type){this.type=type}}
});
win.XukongPet.open();
const out={};
for(const [name,s] of Object.entries(snapshots)){
  assert.equal(win.XukongPet.render(s),true,name);
  const d=el('detail');
  out[name]={label:el('phase-name').textContent,text:d.textContent,bubble:d.dataset.assistantReply,
    verified:d.dataset.verifiedResult,mockVisible:!el('reply-source').hidden};
  assert.ok(el('speech-reply').hidden&&el('speech-stop').hidden,name);
  assert.equal(el('speech-status').textContent,'',name);
  assert.equal(el('speech-toggle').onclick,undefined,name);
  assert.notEqual(doc.body.dataset.speechPose,'live',name);
}
assert.deepEqual(commands,[]);
process.stdout.write(JSON.stringify(out));
"""


class LocalText:
    cloud = False
    def __init__(self):
        self.ready, self.release = Event(), Event()
        self.count=0

    def complete(self, messages, *, cloud_consent=False):
        assert cloud_consent is False
        self.count+=1
        if self.count==1:
            self.ready.set()
            assert self.release.wait(3)
        return ANSWER


def request(core, command=None):
    handler=object.__new__(Handler)
    addr="127.0.0.1:7441"
    origin=f"http://{addr}"
    handler.server=SimpleNamespace(core=core,origin=origin,token="synthetic-no-socket")
    handler.headers=Message()
    for name,value in {"Host":addr,"Origin":origin,"X-Xukong-Key":handler.server.token,
                       "Content-Type":"application/json"}.items():
        handler.headers[name]=value
    replies=[]
    handler.reply=lambda status,body:replies.append((status,body))
    if command is None:
        handler.path="/api/state"
        handler.do_GET()
    else:
        raw=json.dumps(command,ensure_ascii=False).encode()
        handler.headers["Content-Length"]=str(len(raw))
        handler.rfile=BytesIO(raw)
        handler.connection=SimpleNamespace(settimeout=lambda _value:None)
        handler.path="/api/command"
        handler.do_POST()
    (status,data),=replies
    assert status==200,(status,data)
    return data


def wait_state(core, phase):
    until=monotonic()+2
    while monotonic()<until:
        snap=request(core)
        if snap["phase"]==phase:
            return snap
        sleep(.002)
    raise AssertionError("did not observe " + phase)


def main():
    snapshots={}
    with TemporaryDirectory() as root:
        model=LocalText()
        assistant=Assistant(Path(root)/"qa.sqlite3",local_model=model)

        def editor(text, *, approved,cancelled,on_event):
            assert approved is True and not cancelled()
            on_event({"stage":"readback"})
            return {"status":"verified","evidence":"native-editor-readback","app":"Notepad",
                    "sent":True, "openSubmitted":True, "launched":True, "stopRequested":False, "stopConfirmed":False,
                    "length":len(text.encode("utf-16-le"))//2,"submittedCount":1,"freshEmptyVerified":True}

        def no_calculator(*args,**kwargs):
            raise AssertionError("fixture should never request other actions")

        host=Host(assistant,executor=no_calculator,enable_draft=True,draft_executor=editor)
        snapshots["welcome"]=request(host)
        try:
            assert request(host,{"kind":"text","text":"测试普通对话"})=={"ok":True}
            assert model.ready.wait(2)
            snapshots["pending"]=request(host)
        finally:
            model.release.set()
        snapshots["answer"]=wait_state(host,"done")
        assert model.count==1

        assert request(host,{"kind":"text","text":"你能做什么"})=={"ok":True}
        snapshots["help"]=wait_state(host,"done")
        pending=request(host,{"kind":"text","text":PREVIEW})
        snapshots["approval"]=wait_state(host,"awaiting_approval")
        assert request(host,{"kind":"approve","taskId":pending["reviewTaskId"]})=={"ok":True}
        snapshots["verifiedEditor"]=wait_state(host,"done")

        assert request(host,{"kind":"text","text":"测试重复文字"})=={"ok":True}
        snapshots["answerAfterEditor"]=wait_state(host,"done")
        assert model.count==2
        assert snapshots["answerAfterEditor"]["receipt"]["status"]=="verified"  # retained, no longer current
        assert not snapshots["answerAfterEditor"]["receiptCurrent"]

        assistant.local_model=None
        assert request(host,{"kind":"text","text":"测试不可用"})=={"ok":True}
        snapshots["unavailable"]=wait_state(host,"error")
        mock=Host(Assistant(Path(root)/"mock.sqlite3"),external_mock=MockTextFixture(lambda _m:ANSWER))
        assert request(mock,{"kind":"external_request","text":"测试模拟来源"})=={"ok":True}
        rid=request(mock)["externalApproval"]["requestId"]
        assert request(mock,{"kind":"external_confirm","requestId":rid})=={"ok":True}
        snapshots["mock"]=wait_state(mock,"done")

    proc=run(["node","-e",NODE,str(ROOT)],input=json.dumps({"snapshots":snapshots},ensure_ascii=False),
             encoding="utf-8",capture_output=True,timeout=5)
    assert proc.returncode==0, proc.stderr
    results=json.loads(proc.stdout)
    assert snapshots["pending"]["phase"]=="thinking"
    assert results["welcome"]["bubble"]=="true"
    assert snapshots["mock"]["replySource"]=="mock_external"
    assert results["mock"]["mockVisible"] and results["mock"]["bubble"]=="false"
    assert results["verifiedEditor"]["verified"]=="true" and results["verifiedEditor"]["bubble"]=="false"
    for name in ("pending","help","approval","unavailable"):
        assert snapshots[name]["replySource"] is None,name
        assert results[name]["bubble"]=="false" and results[name]["verified"]=="false",name
    for name in ("answer","answerAfterEditor"):
        assert snapshots[name]["replySource"]=="local_chat",(name,results[name])
        actual=results[name]
        assert actual=={"label":"文字回复","text":ANSWER,"bubble":"true","verified":"false","mockVisible":False},actual
    print("9 本机 Host→页面反馈场景通过（虚拟 DOM；无报播状态、播放请求或声卡）")


if __name__=="__main__":
    main()
