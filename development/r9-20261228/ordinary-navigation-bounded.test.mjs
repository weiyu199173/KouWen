// Offline integration fixture. Official auth factory is read from the released
// AppImage source archive; only dummy credentials and mocked session/controller
// state are used. No actual DSH process, persisted user info, model or network.
import assert from 'node:assert/strict';
import {createHash,createHmac} from 'node:crypto';
import {openSync,readSync,closeSync,mkdtempSync,writeFileSync,readFileSync,unlinkSync,rmSync,existsSync} from 'node:fs';
import {join} from 'node:path';import {tmpdir} from 'node:os';
import {actualDesktopPeer,startOrdinaryNavigation,ordinaryPairReady} from './ordinary-navigation.mjs';
const fd=openSync(process.argv[2],'r'),h=Buffer.alloc(16);let auth;
try {
 readSync(fd,h,0,16,0);const b=Buffer.alloc(h.readUInt32LE(12));readSync(fd,b,0,b.length,16);
 let v=JSON.parse(b.toString());for(const name of 'dsh/node_modules/@deepseek-ai/dsh-host-authentication-desktop/lib/index.js'.split('/'))v=v.files[name];
 const s=Buffer.alloc(v.size);readSync(fd,s,0,s.length,8+h.readUInt32LE(4)+Number(v.offset));auth=await import('data:text/javascript;base64,'+s.toString('base64'));
}finally{closeSync(fd)}
assert.equal(createHash('sha256').update(Function.prototype.toString.call(auth.apply)).digest('hex'),'902f4945667c93cb55d75448b76e217fc38535a172ef74ccbf8e58672532d0b5');
const root=mkdtempSync(join(tmpdir(),'kw-nav-two-fictional-')),secret='a'.repeat(64),sign=a=>createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(a)).digest('hex');
const readyPath=join(root,'ordinary-ready.json');writeFileSync(readyPath,JSON.stringify({kind:'ordinary-ready',proof:sign(['kouwen-ordinary-ready-v1',root.split('/').pop()])}),{mode:0o600});
const registry={},sessions=new Map(),agents=new Map(),requests=[];let route,verifier;
const peer={principal:{kind:'owner'},signal:new AbortController().signal,ctx:{registry,fiber:{state:2,parent:{fiber:{state:2,runtime:{name:'host-authentication-desktop',callback:auth.apply}}}}}};
const browserPeer={principal:{kind:'owner'}},connection={browserPeer,createPeer:()=>peer,authentication:{register(x){verifier=x}}};
const ctx={registry,connection,agents,get(k){return {connection:{rpc:{handle(_c,h){route=h;return ()=>{}}}},sessions,sessionProjections:{getProjections(s){return {values:{title:s.title}}}}}[k]},sessionController:{async state({sessionId}){requests.push(sessionId);return {active:sessions.has(sessionId),running:false,queue:[],pendingInput:[]}}}};
const dummy='x'.repeat(43);auth.apply(ctx,{readSecret:()=>dummy});
assert.equal(verifier.authenticate({headers:new Headers({cookie:'dsh-desktop-session='+dummy})}),peer);
assert.equal(verifier.authenticate({headers:new Headers({cookie:'dsh-desktop-session='+'y'.repeat(43)})}),undefined);
assert.equal(actualDesktopPeer(ctx,peer),true);assert.equal(actualDesktopPeer(ctx,browserPeer),false);
const nav=startOrdinaryNavigation(ctx,{root,secret,ownerCurrent:()=>ordinaryPairReady(root,secret)});
const signal=new AbortController().signal,call=(k,p,who=peer)=>route(k,p,signal,who);
const create=(ch,title)=>{const session={id:'session-'+ch.repeat(32),title};const agent={session};sessions.set(session.id,session);agents.set(session.id,agent);return agent};
const a=create('b','Fictional first'),b=create('c','Fictional second');
const g1={taskId:'d'.repeat(32),revision:1,requestId:'e'.repeat(24)},g2={taskId:'f'.repeat(32),revision:1,requestId:'1'.repeat(24)};
let seq=0;const grant=g=>{const nonce=(++seq).toString(16).padStart(64,'0'),expiresAtMs=Date.now()+7000;writeFileSync(join(root,'ordinary-navigation-grant.json'),JSON.stringify({kind:'ordinary-navigation-request',nonce,...g,expiresAtMs,proof:sign(['kouwen-ordinary-navigation-v1',nonce,g.taskId,g.revision,g.requestId,expiresAtMs])}),{mode:0o600});return nonce};
async function open(g,expected){const nonce=grant(g);assert.equal((await call('take',{},browserPeer)).value,null);const ticket=(await call('take',{})).value.ticket;assert.equal((await call('claim',{ticket})).value.sessionId,expected);assert.equal((await call('ack',{ticket,opened:true})).value,true);const result=JSON.parse(readFileSync(join(root,'ordinary-navigation-result-'+nonce+'.json')));assert.equal(result.status,'opened');assert.equal(result.proof,sign(['kouwen-ordinary-navigation-result-v1',nonce,'opened']));assert.equal((await call('take',{})).value,null)}
try{
 assert.equal(nav.complete(a,g1),'Fictional first');assert.equal(nav.complete(b,g2),'Fictional second');
 await open(g1,a.session.id);await open(g2,b.session.id);assert.deepEqual(requests,[a.session.id,b.session.id]);
 grant({...g1,requestId:g2.requestId});assert.equal((await call('take',{})).value,null);
 sessions.delete(a.session.id);grant(g1);assert.equal((await call('take',{})).value,null);
 unlinkSync(readyPath);grant(g2);assert.equal((await call('take',{})).value,null);assert.equal(existsSync(join(root,'ordinary-navigation-ready.json')),false);
 console.log('PASS exact old/new session routing, actual official dummy peer authentication, foreign/forged/deleted/closed rejection, one-shot ACK');
}finally{nav.close();rmSync(root,{recursive:true,force:true})}
