'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const vm=require('node:vm'),test=require('node:test');
const script=fs.readFileSync(path.join(__dirname,'../web/task-review.js'),'utf8');

function load(document){
  const window={};
  vm.runInNewContext(script,{window,document},{filename:'task-review.js'});
  return window.XukongTaskReview;
}

class Node{
  constructor(){this.children=[];this.dataset={};this.hidden=false;this.isConnected=true;this.disabled=false;this.textContent=''}
  get textContent(){return this.text}
  set textContent(value){
    for(const child of this.children)child.isConnected=false;
    this.children=[];
    this.text=value;
  }
  append(...nodes){this.children.push(...nodes)}
  querySelectorAll(){return this.children}
}

test('no default vision capability means no optional DOM access',()=>{
  const api=load({getElementById(){throw Error('vision should remain uninitialized')}});
  const send=()=>{throw Error('default path must not send')};
  api.drawVision(undefined,send);
  api.drawVision(null,send);
  api.drawVision({status:'unrecognized'},send);
  assert.equal(api.hasVisionOffer(),false);
  assert.equal(api.withdrawVision(),false);
});

const ids=['vision-review','vision-review-approval','vision-review-samples','vision-review-status'];
function fixture(){
  const nodes=Object.fromEntries(ids.map(id=>[id,new Node()]));
  assert(!('replaceChildren' in nodes['vision-review-approval']));
  const sample=new Node();sample.dataset.visionSample='left';
  nodes['vision-review-samples'].append(sample);
  const api=load({getElementById:id=>nodes[id]||null,createElement:()=>new Node(),
                  hidden:false,hasFocus:()=>true});
  const request=[];
  const render=view=>api.drawVision(view,(kind,data)=>{
    request.push({kind,...data});return true;
  });
  const approval=nodes['vision-review-approval'];
  return {api,nodes,sample,request,render,approval,status:nodes['vision-review-status'],
          button:()=>approval.children.find(node=>node.textContent.startsWith('确认发送'))};
}
const A='a'.repeat(24), B='b'.repeat(24);
function review(id){
  return {status:'review',ready:true,busy:false,offerId:id,png:'data:image/png;base64,AA==',
          destination:'本机测试替身',prompt:'同一个合成问题'};
}
const clicked={isTrusted:true};
const selected=id=>({status:'result',ready:true,busy:false,offerId:id,
                     decision:{kind:'candidate',candidate:'right',reason:'visible'}});

test('first hand review delegates only the currently displayed offer, and withdrawal masks its late result',()=>{
  const f=fixture();
  f.render({status:'idle',ready:true,busy:false});
  f.sample.onclick({isTrusted:false});
  f.sample.onclick(clicked);
  assert.deepEqual(f.request,[{kind:'vision_prepare',sample:'left'}]);
  f.render(review(A));
  const stale=f.button();
  f.render(review(B));
  stale.onclick(clicked);
  const live=f.button();
  live.onclick({isTrusted:false});
  live.onclick(clicked);
  assert.deepEqual(f.request[1],{kind:'vision_confirm',offerId:B});
  assert.equal(f.request.length,2);
  f.render({status:'waiting',ready:false,busy:true,offerId:B});
  assert.equal(f.api.withdrawVision(),true);
  assert.deepEqual(f.request[2],{kind:'vision_withdraw',offerId:B});
  f.render(selected(B));
  assert.doesNotMatch(f.status.textContent,/右侧/);
  assert.equal(f.api.hasVisionOffer(),false);
});

test('next disabled snapshot clears a previously rendered offer and retires its button',()=>{
  const f=fixture();
  f.render(review(A));
  const stale=f.button();
  f.render(undefined);
  assert.equal(f.nodes['vision-review'].hidden,true);
  assert.equal(f.status.textContent,'');
  assert.equal(f.approval.children.length,0);
  stale.onclick(clicked);
  assert.equal(f.api.hasVisionOffer(),false);
  assert.deepEqual(f.request,[]);
});
