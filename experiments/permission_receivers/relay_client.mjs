// Locked real SDK, explicit fixture-only root, fake one-turn key read through stdin.
import assert from 'node:assert/strict';
import {mkdtemp,rm} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {join,resolve} from 'node:path';
import {tmpdir} from 'node:os';
import {pathToFileURL} from 'node:url';
const r=createRequire(join(resolve('packages/xk-agent'),'package.json'));
assert.equal(r('@deepseek-ai/dsh/package.json').version,'0.3.0-rc.4');
const {DeepSeekHarness}=await import(pathToFileURL(r.resolve('@deepseek-ai/dsh-sdk-client')));
const chunks=[];for await(const part of process.stdin)chunks.push(part);
const {port,secret,goal,wrongImage}=JSON.parse(Buffer.concat(chunks));
assert.ok(Number.isInteger(port)&&port>0&&port<=65535&&typeof secret==='string');
const home=await mkdtemp(join(tmpdir(),'kw-sdk-relay-'));
const env={PATH:process.env.PATH,HOME:home,TMPDIR:home,TEMP:home,TMP:home,USERPROFILE:home,
  DEEPSEEK_BASE_URL:'http://127.0.0.1:'+port,DEEPSEEK_API_KEY:secret,DSH_SYSTEM_PROMPT:'Fixture advice only.'};
const h=new DeepSeekHarness({profile:'sdk-minimal',patches:[resolve('packages/xk-agent/desktop.patch.yml')],env,cwd:home,processCwd:home,dshHome:home,model:'deepseek-flash',approvalRequests:true});
let timer;
try{
 h.client.start();h.client.onRequest(async()=>({outcome:'rejected'}));
 const out=await Promise.race([h.session().run([{type:'text',text:goal},{type:'image',mimeType:'image/png',data:wrongImage??'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII='}]),
 new Promise((_,rej)=>timer=setTimeout(()=>rej(Error('test deadline')),12000))]);
 console.log(out.finishReason==='completed'&&out.finalResponse==='synthetic'?'suggestion':'no-suggestion');
}finally{clearTimeout(timer);try{await h.close()}finally{await rm(home,{recursive:true,force:true})}}
