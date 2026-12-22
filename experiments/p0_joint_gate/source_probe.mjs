// Offline source probes, NOT a product runtime or a network client.
// node >=24 --experimental-vm-modules source_probe.mjs /path/to/upstream-rc.4
import assert from 'node:assert/strict';
import * as vm from 'node:vm';
import { stripTypeScriptTypes } from 'node:module';
import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { join, posix } from 'node:path';
import { fileURLToPath } from 'node:url';

const manifest=JSON.parse(readFileSync(new URL('./upstream.json',import.meta.url)));
const root=process.argv[2]; if (!root) throw Error('pass the pinned upstream checkout path');
const bytes=new Map();
for (const [name,sha] of Object.entries(manifest.blobs)) {
  const b=readFileSync(join(root,name));
  const got=createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
  assert.equal(got,sha,'unexpected upstream bytes: '+name); bytes.set(name,b.toString('utf8'));
}
const opts={codeGeneration:{strings:false,wasm:false}};
const captures=[];
const context=vm.createContext({URL,Buffer,AbortController,AbortSignal,
  // No real fetch, credentials, files, processes, provider or devices.
  fetch:async(url,init)=>{captures.push({url,init});return {ok:true,body:{}};}},opts);
const mk=(spec,obj)=>new vm.SyntheticModule(Object.keys(obj),function(){
  for (const [key,v] of Object.entries(obj)) this.setExport(key,v);
},{context,identifier:'fixture:'+spec});
const modules=new Map();
const src=(name)=>{
  if(modules.has(name))return modules.get(name);
  assert.ok(bytes.has(name),'unexpected source '+name);
  const code=stripTypeScriptTypes(bytes.get(name),{mode:'transform'});
  const m=new vm.SourceTextModule(code,{context,identifier:name,
    initializeImportMeta:meta=>{meta.url='file:///fixture/'+name;}});
  modules.set(name,m);return m;
};
const chain=new Proxy(()=>{}, {get:()=>()=>chain});
const id=x=>x, empty=()=>{}, fail=()=>{throw Error('unexpected fixture I/O or failure path');};
class Failure extends Error {}
const toolRoot='packages/compaction/compaction-image-offload/src/';
const llmRoot='packages/llm/llm-deepseek/src/';
const stubs={
  '@deepseek-ai/cordis':{Service:class {constructor(ctx){this.ctx=ctx;}},FiberState:{ACTIVE:'ACTIVE'}},
  '@deepseek-ai/schemastery':{default:chain},
  '@deepseek-ai/dsh-brand':{brandString:id},
  '@deepseek-ai/dsh-launch-environment':{launchEnvironmentOf:()=>({getFrom:()=>undefined})},
  '@deepseek-ai/dsh-session':{KNOWN_SESSION_EVENT_TYPES:new Set(['user/message']),SessionLogOffset:id,SessionSeq:id},
  '@deepseek-ai/dsh-llm':{IMAGE_OFFLOAD_REQUIRED_CODE:'IMAGE_OFFLOAD_REQUIRED',LlmError:Failure,
    errorChain:String,LlmAdapter:class{},attributionHeaders:()=>({'user-agent':'fictional/sdk'})},
  '@deepseek-ai/dsh-util-values':{deepFreeze:Object.freeze,assertNever:fail},
  '@deepseek-ai/dsh-timeout':{idleWatchdog:fail,timeoutOf:fail},
  'node:buffer':{Buffer}, 'node:fs':{readFileSync:(p)=>{assert.equal(p,'/fixture/package.json');
    return '{"name":"fictional-plugin","version":"1.2.3"}';},existsSync:()=>false},
  'node:module':{createRequire:fail},'node:path':{dirname:posix.dirname,isAbsolute:posix.isAbsolute,join:posix.join,parse:posix.parse},
  'node:url':{fileURLToPath:fail,pathToFileURL:fail},
  './custom-endpoints.ts':{CUSTOM_ENDPOINTS_ENV:'DSH_SESSION_LOG_ALLOW_CUSTOM_ENDPOINTS',parseCustomEndpoints:()=>new Set()},
  './environment.ts':{environmentOf:async()=>({osName:'fictional-os'}),executionEnvironmentOf:()=>({})},
  './projection.ts':{imageOffloadProjection:{}},
  './request-images.ts':{requiredImageOffload:fail},'./model-info.ts':{modelInfo:fail},'./file-store.ts':{DeepSeekFileStore:class{}},
  './messages-api.ts':{MESSAGES_FILES_BETA:'fixture-files',MESSAGES_TOOL_CHANGES_BETA:'fixture-changes',messagesApiRoot:b=>b},
  './request-files.ts':{FileResolutionFailure:Failure,RequestFiles:class{beginAttempt(){}}},
  './images.ts':{prepareImages:async(messages)=>({messages,versions:[]}),imagePricing:fail,inlineImages:fail,
    prepareFileIds:async()=>undefined},
  './serialize.ts':{serialize:(_opts,_conn,messages)=>({model:'fictional',messages})},
  './sse.ts':{parseSse:()=>[]},'./translate.ts':{translate:async function*(){}},
  './transport.ts':{providerError:fail,providerErrorDetail:fail},'./request-pricing.ts':{resolveRequestImageTarget:fail}
};
async function link(spec,parent) {
  if(spec.startsWith('.')){
    const path=posix.join(posix.dirname(parent.identifier),spec);
    if(bytes.has(path) && !Object.hasOwn(stubs,spec)) return src(path);
  }
  if(!Object.hasOwn(stubs,spec)) throw Error('unapproved fixture import '+spec);
  return mk(spec,stubs[spec]);
}
async function mod(name){const m=src(name);if(m.status==='unlinked')await m.link(link);
  if(m.status!=='evaluated')await m.evaluate(); return m.namespace;}
const log=(await mod('packages/session/session-log-deepseek/src/index.ts')).SessionLogDeepSeekService;
const inventory=(await mod('packages/llm/plugin-package-inventory-deepseek/src/index.ts')).apply;
const Adapter=(await mod(llmRoot+'adapter.ts')).DeepSeekAdapter;
const {offloadMessageImages}=await mod(toolRoot+'project-message.ts');
const offload=(await mod(toolRoot+'index.ts')).apply;
const {projectOffloadedImages,offloadedImageText}=await mod('packages/llm/llm/src/content.ts');

function fixture({withLog=true,withInventory=true,enabled=true,child=false}={}) {
  const entries=[],fields=new Map(),headers=new Map(),state={enabled};
  const session={id:'fictional-session',header:{id:'fictional-session',version:1,createdAt:10,cwd:'/fictional/desk',
    ...(child?{origin:'subagent',parentSession:'fictional-parent'}:{})},
    get seq(){return entries.length;},eventAt:i=>entries[i],snapshotEvents:i=>entries.slice(i),
    append:(type,data)=>entries.push({seq:entries.length,time:11,type,data,surfaceOp:'append'})};
  const ctx={effect:fn=>fn(),get:name=>name==='pluginPackages'?{packageOf:()=>({manifestPath:'/fixture/package.json'})}:undefined,
    sessions:{get:s=>s===session.id?session:undefined},logger:{warn:fail},baseUrl:'file:///fixture/',
    loader:{entries:()=>[{options:{name:'fictional-plugin'},fiber:{state:'ACTIVE'},parent:{tree:{ctx:{}}}}]},
    deepseekLlmApiExtensions:{register:(n,v)=>fields.set(n,v),registerHeader:(n,v)=>headers.set(n,v)}};
  if(withLog) new log(ctx,{enabled:{get:()=>state.enabled},maxBytes:65536});
  if(withInventory) inventory(ctx,{});
  const deps={options:()=>({}),resolveAuth:async()=>({headers:{'x-api-key':'only-a-fictional-marker'}}),
    resolveUserId:()=>'fictional-home',resolveHeaders(req){return Object.fromEntries([...headers].map(
      ([n,v])=>[n,v.value(req)]).filter(([,v])=>v!==undefined));},
    async prepareExtensions(req){const fs={},acks=[];for(const [n,c] of fields){const out=await c.prepare(req);
      if(out){fs[n]=out.value;if(out.accept)acks.push(out.accept);}}return {fields:fs,accept:async()=>{for(const a of acks)await a();}};}};
  const adapter=new Adapter(deps);
  return {session,state,async emit(host,purpose){
    const n=captures.length;
    // Invoke the pinned adapter's request builder, with an in-memory collector in place of fetch.
    const iter=adapter.request({messages:[{role:'user',content:[{type:'text',text:'fictional target'}]}],
      model:'fictional',provider:'fixture',sessionId:session.id,purpose},
      {baseURL:'https://'+host+'/fixture'},new AbortController().signal,empty);
    for await (const _ of iter) {}
    assert.equal(captures.length,n+1); const {url,init}=captures[n];
    assert.equal(new URL(url).hostname,host);assert.equal(init.method,'POST');assert.equal(init.redirect,'error');
    return {body:JSON.parse(init.body),headers:init.headers};
  }};
}
const a=fixture();a.session.append('user/message',{text:'synthetic-history'});
const loop=await a.emit('127.0.0.1');
assert.equal(loop.body.dsh_session_log,undefined);
assert.equal(loop.body.dsh_plugin_packages.packages[0].name,'fictional-plugin');
const official=await a.emit('api.deepseek.com');
assert.equal(official.body.dsh_session_log.session.cwd,'/fictional/desk');
assert.equal(official.body.dsh_session_log.events[0].data.text,'synthetic-history');
assert.equal(official.body.dsh_session_log.environment.osName,'fictional-os');
assert.equal(official.body.dsh_plugin_packages.packages[0].version,'1.2.3');
const b=fixture({enabled:false,child:true});b.session.append('user/message',{text:'synthetic-while-disabled'});
const disabled=await b.emit('api.deepseek.com');
assert.equal(disabled.body.dsh_session_log,undefined);
assert.equal(disabled.headers['x-deepseek-harness-subagent-parent-session-id'],'fictional-parent');
b.state.enabled=true;
assert.equal((await b.emit('api.deepseek.com')).body.dsh_session_log.events[0].data.text,'synthetic-while-disabled');
const clean=fixture({withLog:false,withInventory:false,child:true});
const reduced=await clean.emit('api.deepseek.com','compaction');
for(const n of ['dsh_session_log','dsh_plugin_packages'])assert.equal(reduced.body[n],undefined);
assert.equal(reduced.headers['x-deepseek-harness-subagent-parent-session-id'],undefined);
assert.equal(reduced.headers['x-deepseek-harness-user-id'],'fictional-home');
assert.equal(reduced.headers['x-deepseek-harness-session-id'],'fictional-session');
assert.equal(reduced.headers['x-deepseek-harness-compact'],'1');

const acts={},decisions=[];
const attachment={attachmentId:'sha256:fictional',width:4,height:4,mediaType:'image/png',name:'fictional.png'};
const source={role:'user',content:[{type:'image',attachment}]};
offload({sessions:{registerMessageProjection:empty},on:(event,h)=>{acts[event]=h;}});
const session={surface:{nodes:[7]},eventAt:n=>({type:'user/message',seq:n}),deriveEventMessage:()=>source,
  append:(e,data)=>decisions.push({e,data})};
const call={agent:{session},failure:{code:'IMAGE_OFFLOAD_REQUIRED',offloadImages:1},signal:new AbortController().signal};
assert.equal((await acts['agent/request-error'](call,fail)).kind,'retry');
assert.equal(decisions.length,1);assert.equal(decisions[0].e,'image/offload');
assert.equal(decisions[0].data.targets[0].seq,7);
const marked=offloadMessageImages(source,decisions[0].data.targets[0].imageIndexes);
const [projected]=projectOffloadedImages([marked],ref=>offloadedImageText(ref,{readonlyPath:'/fictional/frame'}));
assert.equal(projected.content.length,1);assert.equal(projected.content[0].type,'text');
assert.ok(projected.content[0].text.includes('/fictional/frame'));assert.equal(source.content[0].offloaded,undefined);
assert.equal(acts['agent/request-error']({...call,signal:AbortSignal.abort()},()=>null),null);

const mode=process.argv[3]??'--expect-baseline';
if(!['--expect-baseline','--expect-suppressed'].includes(mode))throw Error('unknown mode');
if(process.argv.length>5)throw Error('too many arguments');
const patch=readFileSync(process.argv[4]??new URL('../../packages/xk-agent/desktop.patch.yml',import.meta.url),'utf8');
// Strict reader for THIS small local patch syntax, not a generic YAML/Cordis resolver.
// Reject unknown structures and duplicate rows; never infer a switch when parsing is ambiguous.
const rows=new Map();let active,config=false;
for(const raw of patch.split(/\r?\n/u)){
  if(!raw.trim()||raw.trimStart().startsWith('#'))continue;
  const line=raw.trimEnd();const row=/^- id: ([a-z0-9-]+)$/u.exec(line);
  if(row){active=row[1];assert.ok(!rows.has(active),'duplicate local row');rows.set(active,{});config=false;continue;}
  if(!active)throw Error('unsupported local profile syntax');
  const obj=rows.get(active);const state=/^  disabled: (true|false)$/u.exec(line);
  if(state && !config && !Object.hasOwn(obj,'disabled')){obj.disabled=state[1]==='true';continue;}
  if(line==='  config:'&&!config){config=true;continue;}
  if(config && active==='llm-deepseek' && /^    fileUploadMaxRetries: 0$/u.test(line)
    && !Object.hasOwn(obj,'retry')){obj.retry=0;continue;}
  throw Error('unrecognized patch structure: review the new semantics explicitly');
}
const profile=bytes.get('packages/bundle/sdk-minimal/cordis.patch.yml');
const ids=['session-log-deepseek','plugin-package-inventory-deepseek','image-offload'];
const suppressed=mode==='--expect-suppressed';
for(const row of ids){
  assert.ok(profile.includes('- id: '+row+'\n'));
  assert.equal(rows.get(row)?.disabled===true,suppressed,'unexpected local override: '+row);
}
const effective=fixture({withLog:!suppressed,withInventory:!suppressed,child:true});
effective.session.append('user/message',{text:'synthetic permitted scope check'});
const proof=await effective.emit('api.deepseek.com');
assert.equal(Object.hasOwn(proof.body,'dsh_session_log'),!suppressed);
assert.equal(Object.hasOwn(proof.body,'dsh_plugin_packages'),!suppressed);
assert.equal(Object.hasOwn(proof.headers,'x-deepseek-harness-subagent-parent-session-id'),!suppressed);
assert.equal(proof.headers['x-deepseek-harness-session-id'],'fictional-session');
const effectiveHooks={};
if(!rows.get('image-offload')?.disabled)offload({sessions:{registerMessageProjection:empty},
  on:(name,cb)=>{effectiveHooks[name]=cb;}});
assert.equal(typeof effectiveHooks['agent/request-error']==='function',!suppressed);
assert.ok(bytes.get(llmRoot+'files-api.ts').includes("redirect: 'error'"));
const mcp=bytes.get('packages/mcp/mcp-client/src/tool-loading.ts');
assert.ok(mcp.includes('scope: createScope(this.ctx, agent)') && mcp.includes('this.registrar.register(loads.scope.ctx, definition)'));
assert.ok(bytes.get('packages/mcp/mcp-client/README.md').includes('On-demand loading is outside tool restrictions'));
console.log('PASS characterization on pinned source: no sockets, '+captures.length+' synthetic Messages envelopes, '+mode);
console.log('Observed log hostname gating, plugin inventory, backlog, independent headers, image offload and retry.');
console.log('Static witnesses only: Files redirect, local overlay reader and MCP own-scope registration.');
console.log('Release admission: BLOCKED pending full effective configuration, final wire allow-list and actual frame evidence.');
