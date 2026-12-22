"use strict";
const fs = require("node:fs"), vm = require("node:vm"), rl = require("node:readline");
const assert = require("node:assert/strict");
const root = process.argv[2];
const send = o => process.stdout.write(JSON.stringify(o) + "\n");
const nodeNow = performance.now.bind(performance);
let next = 0, orderRequests = 0;
const pending = new Map(), timers = new Map(), ev = new Map();
const key = "a".repeat(43), fixtureOrigin = "http://127.0.0.1:7421";
class Element {
  constructor(id = "", text = "") {
    this.id = id; this.textContent = text; this.children = []; this.listeners = new Map();
    this.hidden = false; this.open = false; this.clientWidth = this.offsetWidth = 380;
    this.clientHeight = this.offsetHeight = 300; this.dataset = {}; this.opts = [{}, {}]; this.glyphs = new Set();
    this.classList = {add:x=>this.glyphs.add(x), remove:x=>this.glyphs.delete(x),
      toggle:x=>{ if (!this.glyphs.delete(x)) { this.glyphs.add(x); return true; } return false; }};
  }
  get options() { return this.opts; }
  addEventListener(k, f) { this.listeners.set(k, f); }
  append(...xs) { this.children.push(...xs); }
  replaceChildren(...xs) { this.children = xs; }
  prepend(x) { this.children = [x, ...this.children.filter(q=>q!==x)]; }
  setAttribute() {}
  getContext() { return {}; }
  getBoundingClientRect() {
    if (this.parent) {
      const left=20, top=30+this.parent.children.indexOf(this)*45;
      return {left, top, width:360, height:40, bottom:top+40, right:left+360};
    }
    return {left:10, top:20, width:this.clientWidth, height:this.clientHeight,
      right:10+this.clientWidth, bottom:20+this.clientHeight};
  }
}
const ids = Object.fromEntries(("demo orders candidate reorder cards live anchor mode guide location span match pointer " +
  "status stats start stop summary events connection").split(" ").map(x=>[x,new Element(x)]));
const data = ["星河商店 A-017","星河商店 B-025","山川书局 C-031","春风花店 D-048","山川书局 E-052","星河商店 F-063"];
for (const id of data.keys()) {
  const row = new Element(String(id+1),data[id]); row.dataset.row = String(id+1); row.parent = ids.orders;
  ids.orders.append(row);
}
const listeners = new Map();
const storage = new Map();
const globals = {
  AbortSignal, AbortController, performance:{now:nodeNow}, location:{pathname:"/timeline",hash:"#"+key},
  history:{replaceState(){}}, sessionStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},
  window:{addEventListener(k, f) { const a=ev.get(k)||[]; a.push(f);ev.set(k,a); }},
  document:{getElementById:k=>ids[k],visibilityState:"visible",createElement:()=>new Element(),
    addEventListener:(k,f)=>listeners.set(k,f)},
  MutationObserver:class{observe(){}}, ResizeObserver:class{observe(){}},
  getComputedStyle:()=>({visibility:"visible",opacity:"1"}),
  setTimeout:(f,ms)=>{const id=++next;timers.set(id,{f,ms});return id;},
  clearTimeout:id=>timers.delete(id),
  fetch:(path,opts={})=>{
    assert.ok(path === "/api/timeline" || path === "/api/order-demo", path);
    const method=opts.method||"GET", id=++next;
    if (path==="/api/order-demo") orderRequests++;
    return new Promise(resolve=>{
      pending.set(id,{resolve,held:false,signal:opts.signal});
      send({type:"http",path,method,headers:{...opts.headers,Origin:fixtureOrigin},body:opts.body||null,id});
    });
  },
};
const context=vm.createContext(globals);
vm.runInContext(fs.readFileSync(process.argv[3] || root+"/desktop/pet/web/order-demo.js","utf8"),context);
vm.runInContext(fs.readFileSync(root+"/desktop/pet/web/timeline.js","utf8"),context);

async function settle(){
  for(let n=0;n<100;n++){
    await new Promise(r=>setTimeout(r,3));
    if(!Array.from(pending.values()).some(p=>!p.held)) {
      await new Promise(r=>setImmediate(r));
      if(!Array.from(pending.values()).some(p=>!p.held))return;
    }
  }
  throw Error("fixture transport not settled");
}
async function step(q){
  if(q.op==="view"){}
  else if(q.op==="open"){ids.demo.open=true;ids.demo.ontoggle();}
  else if(q.op==="close"){ids.demo.open=false;ids.demo.ontoggle();}
  else if(q.op==="pointer"){
    const r=ids.orders.children.find(x=>x.dataset.row===String(q.row)).getBoundingClientRect();
    ids.orders.listeners.get("pointermove")({clientX:r.left+r.width/2,
      clientY:r.top+r.height/2,isTrusted:true,pointerType:"mouse"});
  } else if(q.op==="P"){
    for(const f of ev.get("keydown")||[]) f({isTrusted:true,code:"KeyP"});
  } else if(q.op==="reorder"){
    ids.reorder.onclick();
  } else if(q.op==="poll"){
    const timer=Array.from(timers).find(pair=>pair[1].ms===400);
    assert.ok(timer,"missing poll clock");timers.delete(timer[0]);timer[1].f();
  } else if(q.op==="expire_probe"){
    const timer=Array.from(timers).find(pair=>pair[1].ms===1500);
    assert.ok(timer,"missing probe deadline");timers.delete(timer[0]);timer[1].f();
  } else throw Error("unexpected fixture instruction");
  await settle();
  send({type:"view",text:ids.candidate.textContent,connection:ids.connection.textContent,
        hits:ids.orders.children.filter(r=>r.glyphs.has("hit")).map(x=>Number(x.dataset.row)),
        orderRequests, held:Array.from(pending.values()).filter(p=>p.held).length});
}
rl.createInterface({input:process.stdin,crlfDelay:Infinity}).on("line",line=>{
  try {
    const q=JSON.parse(line);
    if(q.op==="hold" || q.op==="reply"){
      const p=pending.get(q.id);assert.ok(p);
      if(q.op==="hold"){p.held=true;return;}
      pending.delete(q.id);p.resolve({ok:q.status===200,json:async()=>q.payload});
      return;
    }
    step(q).catch(e=>{send({error:e.stack});process.exitCode=1;});
  } catch(e){send({error:e.stack});process.exitCode=1;}
});
