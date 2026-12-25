'use strict';
// Explicit split-DOM fixture: actual shipped scripts/state module, no browser,
// network, model, device or native operation. Native QA stays independent.
const vm=require('node:vm'), fs=require('node:fs'), path=require('node:path');
const assert=require('node:assert/strict'), test=require('node:test');
const web=path.join(__dirname,'../web');
const qa=JSON.parse(require('node:child_process').execFileSync('python3',['-B','-c',
  "import json; from desktop.qa.native_three_orb_preview import preview_assets; r=preview_assets('canvas2d',glass_sample=True); print(json.dumps({k:v[0].decode() for k,v in r.items()},ensure_ascii=False))"],
  {cwd:path.resolve(__dirname,'../../..'),encoding:'utf8',maxBuffer:2*1024*1024}));
const read=name=>qa[name==='index.html'?'/':'/'+name]??fs.readFileSync(path.join(web,name),'utf8');
function fixture(size={}){
  const viewport={w:size.width??388,h:size.height??540};
  const els=new Map(), commands=[], events=new Map(), vault=new Map();
  let doc, now=100, tick;
  const node=(id,attrs='')=>{
    const at=Object.fromEntries([...attrs.matchAll(/([\w-]+)="([^"]*)"/g)].map(r=>[r[1],r[2]]));
    return {id,attrs:at,hidden:/\s+hidden(?:\s|>|$)/.test(attrs),textContent:'',value:at.value||'',type:at.type||'',
      min:at.min||'',max:at.max||'',dataset:{},checked:false,disabled:false,children:[],listeners:{},
      style:{items:{},getPropertyValue(k){return this.items[k]||''},setProperty(k,v){this.items[k]=v}},
      // Explicit layout-double for the inert native DOM measurement: use
      // differently sized boxes, not a claim of actual browser metrics.
      getBoundingClientRect(){
        if(this.className==='pet-brief'&&this.dataset.contentOnly==='true'){
          const summary=this.children[0]?.children.find(c=>c.className==='pet-brief-summary')?.textContent||'';
          const compact=viewport.h<=350,scale=compact?20:22,
            lines=compact?viewport.h<=253?1:2:viewport.h>=446?4:viewport.h>=380?3:2;
          const room=Math.min(280,viewport.w-(compact?12:28))-43;
          const n=Math.max(1,Math.floor(room/(compact?14:15)));
          return {height:Math.min(lines,Math.max(1,Math.ceil(Array.from(summary).length/n)))*scale+(compact?16:18)};
        }
        return {height:0};
      },
      get valueAsNumber(){return Number(this.value)},contains(el){return el===this},
      addEventListener(k,fn){this.listeners[k]=fn},querySelectorAll(){return []},
      querySelector(){return {textContent:''}},held:false,matches(){return this.held},
      setAttribute(k,v){at[k]=String(v)},getAttribute(k){return at[k]},focus(){doc.activeElement=this},scrollIntoView(){},
      append(...items){this.children.push(...items)},removeChild(item){this.children.splice(this.children.indexOf(item),1)},replaceChildren(...items){this.children=items}};
  };
  for(const m of read('index.html').matchAll(/<([A-Za-z][\w.-]*)\b([^>]*?\sid="([^"]+)"[^>]*)>/g))
    els.set(m[3],node(m[3],m[2]));
  const $=id=>{assert.ok(els.has(id),id);return els.get(id)};
  doc={getElementById:$,querySelector:sel=>sel==='#pet-shortcuts'?$('pet-shortcuts'):null,
    createElement:id=>node(id),body:node('body'),activeElement:null,hidden:false,hasFocus:()=>true,addEventListener(){}};
  const window={addEventListener(k,fn){events.set(k,fn)},dispatchEvent(e){
    if(e.type==='xukong-command'){commands.push(e);return false}
    events.get(e.type)?.(e);return true}};
  const context=vm.createContext({document:doc,window,performance:{now:()=>now},innerWidth:viewport.w,innerHeight:viewport.h,
    CSS:{supports:()=>true},matchMedia:()=>({matches:false,addEventListener(){}}),sessionStorage:{getItem:k=>vault.get(k),setItem:(k,v)=>vault.set(k,v)},
    MutationObserver:class{observe(){}},Event:class{constructor(type){this.type=type}},
    CustomEvent:class{constructor(type,o){this.type=type;this.detail=o.detail}},
    setTimeout:fn=>{tick=fn;return 1},clearTimeout(){},requestAnimationFrame:fn=>{tick=fn;return 1},cancelAnimationFrame(){tick=null}});
  vm.runInContext(read('task-briefing.js'),context);
  window.XukongTaskBriefing=context.XukongTaskBriefing;
  vm.runInContext(read('pet.js'),context);
  const api=window.XukongPet, click=id=>$(id).onclick({isTrusted:true,detail:0});
  return {$,api,click,commands,window,doc,storedAppearance:()=>vault.get('xukong-appearance-v1'),observe:s=>{api.render(s);api.observeHost(s)},
    resize:(w,h)=>{viewport.w=context.innerWidth=w;viewport.h=context.innerHeight=h;events.get('resize')?.()},
    step:ms=>{now+=ms;const fn=tick;tick=null;fn?.()}};
}

test('actual served visual preview has only mic and keyboard, no task target or stale technical notice, and cannot send',()=>{
  const f=fixture(),{$}=f;
  const s={phase:'idle',taskId:null,dshTextOnly:true,dshTextReceiver:'deepseek',receiptCurrent:false,
    officialTextPreview:{available:false},officialWorkbench:{available:false}};
  f.observe(s);
  assert.equal($('pet-quickbar').hidden,true);
  assert.equal($('pet-quickbar').dataset.open,'false');
  assert.equal($('pet-keyboard').hidden,true);
  assert.equal($('voice').hidden,true);
  f.click('summon');
  assert.equal($('pet-quickbar').hidden,false);
  assert.equal($('pet-quickbar').dataset.open,'true');
  assert.equal($('pet-quickbar').getAttribute('aria-hidden'),'false');
  assert.equal($('pet-keyboard').hidden,false);assert.equal($('voice').hidden,false);
  assert.equal($('pet-tasks').hidden,true);assert.equal($('pet-tasks').disabled,true);
  // Even an impossible direct callback cannot create a task action or notice.
  f.click('pet-tasks');f.api.openTasks();f.api.open();
  assert.equal($('notice').textContent,'');assert.equal(f.commands.length,0);
  f.click('voice');assert.equal($('voice-card').hidden,true);assert.equal(f.commands.length,0);
  f.click('pet-keyboard');
  assert.equal($('panel').dataset.petView,'keyboard');
  assert.equal($('message').getAttribute('placeholder'),'输入内容');
  $('message').value='本地视觉文字';$('message').listeners.input();
  assert.equal($('send').disabled,true);
  $('composer').onsubmit({preventDefault(){},isTrusted:true});
  f.observe(s);assert.equal($('pet-tasks').hidden,true);assert.equal(f.commands.length,0);
  assert.equal($('pet-quickbar').dataset.open,'true');
  f.click('summon');
  assert.equal($('pet-quickbar').dataset.open,'false');
  assert.equal($('pet-quickbar').hidden,true);
  assert.equal($('pet-keyboard').hidden,true);assert.equal($('voice').hidden,true);
  assert.equal(f.commands.length,0);
});
test('same scoped liquid surface token covers brief, notice, input and the slim capsule; no task/Stop hit style',()=>{
  const css=read('three-orb-preview.css');
  assert.match(css,/--preview-fill:rgba\(251,248,244,\.60\)/);
  assert.match(css,/--preview-surface:var\(--preview-glass\),var\(--preview-fill\)/);
  assert.match(css,/#pet-quickbar\[data-open=true\],[\s\S]*?#voice-card,\.pet-mini-glass,#task-briefs \.pet-brief[\s\S]*?#composer \.input-line\{[\s\S]*?background:var\(--preview-surface\)!important/);
  const official=read('pet-interaction.css');
  assert.match(official,/#pet-quickbar\[data-open=true\]\{[\s\S]*?gap:0;height:28px;padding:0 2px;[\s\S]*?pointer-events:none/);
  assert.match(official,/#pet-quickbar button:not\(\[hidden\]\)\{[\s\S]*?width:28px;height:26px;[\s\S]*?background:transparent!important/);
  assert.match(css,/#pet-quickbar button:not\(\[hidden\]\)\{[\s\S]*?background:transparent!important/);
  assert.doesNotMatch(css,/#pet-quickbar[^{}]*\{[^{}]*(?:width|height):(?:62|28|26)px/);
  assert.match(official,/#pet-shortcuts button > span\{display:none!important\}/);
  assert.match(css,/#pet-quickbar:not\(\[data-open=true\]\)/);
  const page=read('index.html');
  const quickbar=/<div id="pet-quickbar"[^>]*>([\s\S]*?)<\/div><button id="pet-tasks"/.exec(page);
  assert.ok(quickbar);assert.deepEqual([...quickbar[1].matchAll(/<button id="([^"]+)"/g)].map(m=>m[1]),['pet-keyboard','voice']);
  const original=fs.readFileSync(path.join(web,'index.html'),'utf8');
  assert.equal((original.match(/id="pet-quickbar"/g)||[]).length,1);
  assert.equal((page.match(/id="pet-quickbar"/g)||[]).length,1);
  assert.equal((page.match(/id="pet-keyboard"/g)||[]).length,1);
  assert.equal((page.match(/id="voice"/g)||[]).length,1);
  assert.match(qa['/pet.js'],/function command\(kind,extra=\{\},hostAck=null\)\{return false;\}/);
  assert.doesNotMatch(fs.readFileSync(path.join(web,'pet.js'),'utf8'),/function command\(kind,extra=\{\},hostAck=null\)\{return false;\}/);
  assert.match(css,/#pet-tasks,\s*html\[data-orb-preview\] #pet-shortcuts #stop\{display:none!important;pointer-events:none!important\}/);
  assert.match(css,/color:var\(--preview-ink\)!important/);
  assert.doesNotMatch(qa['/pet.js'],/请手动切换到官方工作台查看会话|本轮试验已使用/);
  assert.match(fs.readFileSync(path.join(web,'pet.js'),'utf8'),/请手动切换到官方工作台查看会话|本轮试验已使用/);
});
