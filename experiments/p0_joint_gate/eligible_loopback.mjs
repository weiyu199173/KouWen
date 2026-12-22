// Isolated SDK experiment; no new dependencies or installation, no model service.
// node eligible_loopback.mjs EXISTING_LOCKED_XK_PACKAGE OLD_PATCH NEW_PATCH
import assert from 'node:assert/strict';
import { once } from 'node:events';
import { createServer } from 'node:http';
import { readFile, mkdtemp, rm } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { join,resolve } from 'node:path';
import { tmpdir } from 'node:os';
import { createHash } from 'node:crypto';
import { fileURLToPath,pathToFileURL } from 'node:url';

const [pkg,initial,candidate]=process.argv.slice(2);
if(!pkg||!initial||!candidate)throw Error('pass package directory and both pinned patch paths');
const scripts=createRequire(join(resolve(pkg),'package.json'));
for(const mod of ['@deepseek-ai/dsh','@deepseek-ai/dsh-sdk-client']){
  assert.equal(scripts(mod+'/package.json').version,'0.3.0-rc.4');}
for(const [path,expected] of [[initial,'94b607dff50f252b52ae23f25a85a1b23c996520'],
                              [candidate,'7f9491dc7b96b3b4eb7a4f950e4ff7571daf6277']]){
  const b=await readFile(path);assert.equal(createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex'),
    expected,'review a changed configuration before running');}
const {DeepSeekHarness}=await import(pathToFileURL(scripts.resolve('@deepseek-ai/dsh-sdk-client')));
const guard=fileURLToPath(new URL('./loopback_only.cjs',import.meta.url));
const token='offline-fixture';
const goal='KOUWEN_SYNTHETIC_EGRESS_123';
const host='127.0.0.1';
for(const [tag,patch,eligible,suppressed] of [
  ['original-normal',initial,false,false],['original-eligible',initial,true,false],
  ['patched-eligible',candidate,true,true]]){
  const home=await mkdtemp(join(tmpdir(),'kouwen-eligible-local-'));
  const wire=[],marker=join(home,'guard.ready');
  const server=createServer(async(req,res)=>{
    if(req.socket.remoteAddress!==host||req.method!=='POST'||!req.url?.endsWith('/messages')){
      res.writeHead(404);res.end();return;}
    const chunks=[];let size=0;
    for await(const b of req){size+=b.length;if(size>2*1024*1024){res.destroy();return;}chunks.push(b);}
    const body=JSON.parse(Buffer.concat(chunks).toString());
    // Record booleans only. Do not log the local SDK's full session, paths, identity values or headers.
    wire.push({log:Object.hasOwn(body,'dsh_session_log'),containsGoal:JSON.stringify(body.dsh_session_log??{}).includes(goal),
      hasCwd:typeof body.dsh_session_log?.session?.cwd==='string',hasOs:typeof body.dsh_session_log?.environment?.osName==='string',
      inventory:Object.hasOwn(body,'dsh_plugin_packages'),hasPackages:(body.dsh_plugin_packages?.packages?.length??0)>0,
      userHeader:typeof req.headers['x-deepseek-harness-user-id']==='string',
      sessionHeader:typeof req.headers['x-deepseek-harness-session-id']==='string',
      goalInPrompt:JSON.stringify(body.messages).includes(goal),tools:(body.tools??[]).length});
    res.writeHead(200,{'content-type':'text/event-stream'});
    for(const e of [
      {type:'message_start',message:{id:'fixture',model:'deepseek-flash',usage:{input_tokens:1,output_tokens:0}}},
      {type:'content_block_start',index:0,content_block:{type:'text',text:''}},
      {type:'content_block_delta',index:0,delta:{type:'text_delta',text:'fixture suggestion'}},
      {type:'content_block_stop',index:0},{type:'message_delta',delta:{stop_reason:'end_turn'},usage:{output_tokens:1}},
      {type:'message_stop'}])res.write('event: '+e.type+'\ndata: '+JSON.stringify(e)+'\n\n');
    res.end();
  });
  let h,timer;
  try{
    server.listen(0,host);await once(server,'listening');
    const base='http://'+host+':'+server.address().port;
    const env={HOME:home,USERPROFILE:home,PATH:process.env.PATH,TEMP:home,TMP:home,TMPDIR:home,
      DEEPSEEK_API_KEY:token,DEEPSEEK_BASE_URL:base,DSH_SYSTEM_PROMPT:'Synthetic probe, advice only',
      NODE_OPTIONS:'--require '+JSON.stringify(guard),XK_FIXTURE_GUARD_MARKER:marker,
      ...(eligible?{DSH_SESSION_LOG_ALLOW_CUSTOM_ENDPOINTS:host}:{})};
    h=new DeepSeekHarness({profile:'sdk-minimal',patches:[resolve(patch)],cwd:home,processCwd:home,dshHome:home,
      env,model:'deepseek-flash',approvalRequests:true});
    h.client.start();h.client.onRequest(async()=>({outcome:'rejected'}));
    const result=await Promise.race([h.session().run([{type:'text',text:goal}]),
      new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('bounded local fixture timeout')),25000);})]);
    assert.equal(result.finishReason,'completed');assert.equal(result.finalResponse,'fixture suggestion');
    assert.equal(await readFile(marker,'utf8'),'ready');assert.equal(wire.length,1);
    assert.deepEqual(wire[0],{log:eligible&&!suppressed,containsGoal:eligible&&!suppressed,hasCwd:eligible&&!suppressed,
      hasOs:eligible&&!suppressed,inventory:!suppressed,hasPackages:!suppressed,userHeader:true,sessionHeader:true,
      goalInPrompt:true,tools:0});
    console.log(tag+': '+JSON.stringify(wire[0])+'; 1 local Messages request');
  } finally {
    clearTimeout(timer);
    try{if(h)await h.close();}finally{
      server.closeAllConnections();await new Promise(done=>server.close(done));await rm(home,{recursive:true,force:true});
    }
  }
}
