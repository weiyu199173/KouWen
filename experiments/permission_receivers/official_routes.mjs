// Evaluate the locked SDK's default route choice without DNS, TCP or HTTP services.
import assert from 'node:assert/strict';
import {mkdtemp,readFile,rm} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {join,resolve} from 'node:path';
import {tmpdir} from 'node:os';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {createHash} from 'node:crypto';
const app=resolve(process.argv[2]??'packages/xk-agent');
const r=createRequire(join(app,'package.json'));
for(const name of ['@deepseek-ai/dsh','@deepseek-ai/dsh-sdk-client'])
  assert.equal(r(name+'/package.json').version,'0.3.0-rc.4');
const patch=join(app,'desktop.patch.yml'),bytes=await readFile(patch);
assert.equal(createHash('sha1').update('blob '+bytes.length+'\0').update(bytes).digest('hex'),'7f9491dc7b96b3b4eb7a4f950e4ff7571daf6277');
const {DeepSeekHarness}=await import(pathToFileURL(r.resolve('@deepseek-ai/dsh-sdk-client')));
const prepend=fileURLToPath(new URL('./offline_transport.cjs',import.meta.url));
const home=await mkdtemp(join(tmpdir(),'kw-default-rc4-'));
const trace=join(home,'safe-counts');
const env={PATH:process.env.PATH,HOME:home,USERPROFILE:home,TMPDIR:home,TMP:home,TEMP:home,
 DEEPSEEK_API_KEY:'offline-fixture',DSH_SYSTEM_PROMPT:'Fixture advice only.',
 XK_FIXTURE_TRACE:trace,NODE_OPTIONS:'--require '+JSON.stringify(prepend)};
const h=new DeepSeekHarness({profile:'sdk-minimal',patches:[patch],cwd:home,processCwd:home,dshHome:home,env,model:'deepseek-flash',approvalRequests:true});
let timer;
try{
 h.client.start();h.client.onRequest(async()=>({outcome:'rejected'}));
 const result=await Promise.race([h.session().run([{type:'text',text:'SYNTHETIC-PERMISSION-MARKER'},{type:'image',mimeType:'image/png',data:'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='}]),
     new Promise((_,rej)=>{timer=setTimeout(()=>rej(Error('bounded fixture timeout')),18000)})]);
 assert.equal(result.finishReason,'completed');assert.equal(result.finalResponse,'synthetic suggestion');
}finally{
 clearTimeout(timer);
 try{await h.close();const rows=(await readFile(trace,'utf8')).trim().split('\n').map(s=>JSON.parse(s));console.log(JSON.stringify(rows));
 assert.deepEqual(rows.filter(e=>!e.guard).map(e=>[e.method,e.path]),[['GET','/models'],['POST','/anthropic/v1/files'],['POST','/anthropic/v1/messages']]);
 assert.equal(rows.filter(e=>e.guard==='in-memory-only').length,1);for(const e of rows.filter(e=>!e.guard))assert.equal(e.key,true);
 assert.equal(rows[1].hasBody,false);assert.equal(rows[2].hasPixels,true);assert.equal(rows[3].imageRef,true);assert.equal(rows[3].goal,true);
 assert.equal(rows[3].tools,0);assert.equal(rows[3].optionalFields,false);assert.equal(rows[3].userId,true);assert.equal(rows[3].sessionId,true)
 }finally{await rm(home,{recursive:true,force:true})}
}
