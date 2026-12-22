'use strict';
// Stock pet.js and bridge.js over the actual Host HTTP routes. The DOM and the
// model are fixtures; this is not a native window, microphone, or speaker test.
const assert=require('node:assert/strict'), test=require('node:test'), vm=require('node:vm');
const fs=require('node:fs'), os=require('node:os'), path=require('node:path');
const {spawn}=require('node:child_process'), {once}=require('node:events'), readline=require('node:readline');
const {setTimeout:delay}=require('node:timers/promises');
const root=path.resolve(__dirname,'../../..'), web=path.join(root,'desktop/pet/web');
const REPLY='这是一条独立的测试文字回复。';
const APP=`
import json, sys
from pathlib import Path
from desktop.assistant import Assistant
from desktop.host import Host, make_server
class TextOnly:
    cloud = False
    def complete(self, *_a, **_k):
        return sys.argv[2]
def forbidden(*_a, **_k):
    raise AssertionError("no native operation may run in this fixture")
assistant = Assistant(Path(sys.argv[1]) / 'profile.sqlite3', local_model=TextOnly())
with make_server(Host(assistant, executor=forbidden, draft_executor=forbidden, enable_draft=True)) as server:
    print(json.dumps([server.origin, server.token]), flush=True)
    server.serve_forever()
`;
async function until(check, label) {
  const limit=performance.now()+4000;
  while(performance.now()<limit) {
    if(check())return;
    await delay(10);
  }
  assert.fail(label);
}
function panel(origin,key){
  const nodes=new Map(), events=new Map(), vault=new Map(), requests=[], timers=new Set();
  let doc,state;
  const html=fs.readFileSync(path.join(web,'index.html'),'utf8');
  function element(id,attrs=''){
    const at=Object.fromEntries([...attrs.matchAll(/([\w-]+)="([^"]*)"/g)].map(m=>[m[1],m[2]]));
    return {id, hidden:/\s+hidden(?:\s|>|$)/.test(attrs), textContent:'', value:at.value||'',
      type:at.type||'', min:at.min||'', max:at.max||'', dataset:{}, disabled:false,
      style:{values:{},getPropertyValue(k){return this.values[k]||''},setProperty(k,v){this.values[k]=v}},
      get valueAsNumber(){return Number(this.value)}, contains(el){return el===doc.activeElement},
      listeners:{},addEventListener(k,fn){this.listeners[k]=fn},querySelectorAll(){return []},
      querySelector(){return {textContent:''}},setAttribute(k,v){at[k]=String(v)},
      getAttribute(k){return at[k]},focus(){doc.activeElement=this},scrollIntoView(){}};
  }
  for(const m of html.matchAll(/<([A-Za-z][\w.-]*)\b([^>]*?\sid="([^"]+)"[^>]*)>/g))
    nodes.set(m[3],element(m[3],m[2]));
  const $=id=>{assert.ok(nodes.has(id),id);return nodes.get(id)};
  doc={getElementById:$,body:element('body'),activeElement:null,hidden:false,hasFocus:()=>true,addEventListener(){}};
  const w={addEventListener(k,fn){events.set(k,fn)},dispatchEvent(e){events.get(e.type)?.(e);return !e.defaultPrevented}};
  const context=vm.createContext({document:doc,window:w,CSS:{supports:()=>true},
    matchMedia:()=>({matches:false,addEventListener(){}}),
    MutationObserver:class{observe(){}}, Event:class{constructor(type){this.type=type}},
    CustomEvent:class{constructor(type,opt){this.type=type;this.detail=opt.detail}preventDefault(){this.defaultPrevented=true}},
    sessionStorage:{getItem:k=>vault.get(k),setItem:(k,v)=>vault.set(k,v)},
    location:{hash:'#'+key,pathname:'/'},history:{replaceState(){}},AbortController,AbortSignal,
    performance,innerWidth:680,innerHeight:525,
    setTimeout(fn,ms){const id=setTimeout(()=>{timers.delete(id);fn()},ms);timers.add(id);return id},
    clearTimeout(id){timers.delete(id);clearTimeout(id)},
    async fetch(p,o){
      assert.ok(p==='/api/state'||p==='/api/command',p);
      const item=o.body?{body:JSON.parse(o.body)}:null;
      if(item)requests.push(item);
      const r=await fetch(origin+p,{...o,headers:{...o.headers,Origin:origin}});
      const data=await r.json();
      if(item)item.status=r.status;
      else if(r.ok)state=data;
      return {ok:r.ok,status:r.status,json:async()=>data};
    },
  });
  for(const f of ['pet.js','bridge.js'])vm.runInContext(fs.readFileSync(path.join(web,f),'utf8'),context,{filename:f});
  w.XukongPet.open();
  return {$,requests,state:()=>state,close(){for(const id of timers)clearTimeout(id)},submit(text){
    $('message').focus();$('message').value=text;$('message').listeners.input({isTrusted:true});
    $('composer').onsubmit({isTrusted:true,preventDefault(){}});
  }};
}
test('unconfigured mic does not replace a finished text bubble or pending manual Stop',{timeout:14000},async t=>{
  const temp=fs.mkdtempSync(path.join(os.tmpdir(),'xukong-no-mic-'));
  const child=spawn(process.env.PYTHON||'python3',['-B','-c',APP,temp,REPLY],{cwd:root,stdio:['ignore','pipe','inherit']});
  const out=readline.createInterface({input:child.stdout});
  t.after(async()=>{out.close();if(child.exitCode===null&&child.signalCode===null){
    const exited=once(child,'exit');child.kill();await exited;
  }fs.rmSync(temp,{recursive:true,force:true})});
  const [line]=await Promise.race([once(out,'line'),once(child,'exit').then(()=>{throw Error('Host did not start')})]);
  const [origin,key]=JSON.parse(line);
  assert.match(origin,/^http:\/\/127\.0\.0\.1:\d+$/);
  const f=panel(origin,key), {$}=f;
  t.after(()=>f.close());
  await until(()=>f.state()?.voice?.available===false,'Host never reported the mic unavailable');
  f.submit('拟一句虚构展签的说明');
  await until(()=>$('detail').textContent===REPLY,'committed bubble never arrived');
  assert.equal($('detail').dataset.assistantReply,'true');
  assert.equal($('phase-name').textContent,'文字回复');

  const mic=()=> $('voice').onclick({isTrusted:true});
  mic();
  await until(()=>$('voice-status').textContent.includes('未配置')&&!$('voice-status').hidden || $('detail').textContent!==REPLY,
    'unavailable click did not settle');
  const after={phase:f.state().phase,replySource:f.state().replySource,
    bubble:$('detail').dataset.assistantReply==='true'&&$('detail').textContent===REPLY,
    micOff:f.state().voice.active===false, sent:f.requests.map(x=>x.body.kind)};
  t.diagnostic(JSON.stringify(after));
  assert.deepEqual(after,{phase:'done',replySource:'local_chat',bubble:true,micOff:true,sent:['text']});
  assert.equal($('voice').getAttribute('aria-label'),'麦克风未配置');
  assert.equal($('notice').textContent,'');  // Do not write the shared task notice.
  assert.equal($('speech-reply').hidden,true);
  assert.equal($('speech-stop').hidden,true);

  f.submit('在系统编辑器里写一份未保存草稿：仅用于测试本次撤回。');
  await until(()=>$('approval').hidden===false,'expected pending manual approval');
  const taskId=f.state().taskId;
  mic();
  assert.equal($('stop').disabled,false);
  $('stop').onclick({isTrusted:true});
  await until(()=>f.state()?.phase==='paused','independent Stop never reached the Host');
  assert.deepEqual(f.requests.slice(1),[
    {body:{kind:'text',text:'在系统编辑器里写一份未保存草稿：仅用于测试本次撤回。'},status:200},
    {body:{kind:'stop',taskId},status:200},
  ]);
  assert.deepEqual(f.state().receipt,{taskId,status:'not-started'});
  assert.equal(f.state().voice.active,false);
});
