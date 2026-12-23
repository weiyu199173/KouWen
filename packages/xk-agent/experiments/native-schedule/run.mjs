// Official DSH schedule + actual locked SDK, all synthetic. Three processes
// share only the test profile; no real model, media or external tools.
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {once} from 'node:events'
import {mkdtemp,writeFile,readFile,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {fileURLToPath,pathToFileURL} from 'node:url'
import {randomUUID} from 'node:crypto'
import {DeepSeekHarness} from '@deepseek-ai/dsh-sdk-client'
const dir=fileURLToPath(new URL('.',import.meta.url))
const root=join(dir,'../..')
const nap=ms=>new Promise(r=>setTimeout(r,ms))
const home=await mkdtemp(join(tmpdir(),'kw-official-schedule-'))
const rootId='session-'+randomUUID().replaceAll('-','')
const seedFile=join(home,'schedule-ids.json')
let harness,stage='seed',total=0,held,denials=0
const active=new Set()
function send(res){
  const frames=[
    {type:'message_start',message:{id:'msg_qa_'+total,model:'deepseek-flash',usage:{input_tokens:3,output_tokens:0}}},
    {type:'content_block_start',index:0,content_block:{type:'text',text:''}},
    {type:'content_block_delta',index:0,delta:{type:'text_delta',text:'QA_FICTIONAL_REPLY'}},
    {type:'content_block_stop',index:0},
    {type:'message_delta',delta:{stop_reason:'end_turn'},usage:{output_tokens:1}},
    {type:'message_stop'}]
  res.writeHead(200,{'content-type':'text/event-stream'})
  res.end(frames.map(e=>`event: ${e.type}\ndata: ${JSON.stringify(e)}\n\n`).join(''))
}
const server=createServer(async(req,res)=>{
  active.add(res);res.once('close',()=>active.delete(res))
  try{
    assert.equal(req.url,'/v1/messages');assert.equal(req.method,'POST')
    assert.ok(++total<=2)
    const chunks=[];let n=0
    for await(const c of req){n+=c.length;assert.ok(n<262144);chunks.push(c)}
    const b=JSON.parse(Buffer.concat(chunks))
    assert.equal(b.model,'deepseek-flash');assert.equal(b.max_tokens,512)
    assert.equal(b.thinking.type,'disabled');assert.deepEqual(b.tools,[])
    assert.ok(b.messages.every(m=>m.content.every(c=>c.type==='text')))
    assert.equal(req.headers['x-deepseek-harness-session-id'],rootId)
    if(total===1){assert.equal(stage,'seed');assert.ok(JSON.stringify(b.messages).includes('QA_SEED'));send(res)}
    else{
      assert.equal(stage,'restart')
      const data=JSON.stringify(b.messages)
      assert.ok(data.includes('QA_ONLY_RECURRING'))
      assert.ok(!data.includes('QA_ONLY_PAUSED')&&!data.includes('QA_ONLY_DELETED'))
      held=res
    }
  }catch(e){denials++;res.writeHead(400);res.end('fixture refused')}
})
async function report(file){
  const end=performance.now()+9000
  while(performance.now()<end){
    try{const r=JSON.parse(await readFile(file,'utf8'));assert.equal(r.ok,true,r.message);return r}
    catch(e){if(e.code!=='ENOENT')throw e}
    await nap(30)
  }
  throw Error('probe report deadline')
}
const evidence=[]
try{
  server.listen(0,'127.0.0.1');await once(server,'listening')
  const port=server.address().port
  for(stage of ['seed','restart','verify']){
    const patch=join(home,stage+'.patch.yml'),goFile=join(home,stage+'.go'),reportFile=join(home,stage+'.json')
    await writeFile(patch,JSON.stringify([{insert:[
      {id:'storage',name:'@deepseek-ai/dsh-storage'},
      {id:'storage-json',name:'@deepseek-ai/dsh-storage-json',config:{root:join(home,'storages')}},
      {id:'storage-domain',name:'@deepseek-ai/dsh-storage-domain',config:{backend:'json'}},
      {id:'schedule',name:'@deepseek-ai/dsh-schedule'},
      {id:'qa-schedule-probe',name:pathToFileURL(join(dir,'probe.mjs')).href,config:{rootId,stage,seedFile,reportFile,goFile}}
    ]}]),{mode:0o600})
    const env={HOME:home,USERPROFILE:home,TMPDIR:home,TEMP:home,TMP:home,PATH:process.env.PATH,
      DEEPSEEK_API_KEY:'offline-fixture',DEEPSEEK_BASE_URL:'http://127.0.0.1:'+port,XK_TEAM_TEST_PORT:String(port),
      XK_SCHEDULE_QA_OFFSET:stage==='seed'?'0':'185000',
      NODE_OPTIONS:'--import='+pathToFileURL(join(root,'experiments/native-team/loopback-guard.mjs')).href+' --import='+pathToFileURL(join(dir,'clock.mjs')).href,
      DSH_SYSTEM_PROMPT:'仅本机合成文字用例，不操作电脑，不使用外部工具。'}
    harness=new DeepSeekHarness({profile:'sdk-minimal',patches:[join(root,'desktop.patch.yml'),patch],
      cwd:home,processCwd:home,dshHome:home,env,model:'deepseek-flash',reasoningEffort:'off',maxTokens:512,
      approvalRequests:true,requestTimeoutMs:12000})
    harness.client.start();harness.client.onRequest(async()=>({outcome:'rejected'}))
    if(stage==='seed'){
      const result=await harness.session(rootId).run([{type:'text',text:'QA_SEED'}])
      assert.equal(result.finalResponse,'QA_FICTIONAL_REPLY')
    }else await harness.resumeSession(rootId)
    await writeFile(goFile,'go',{mode:0o600})
    const r=await report(reportFile);evidence.push(r)
    if(stage==='restart'){
      assert.equal(total,2);assert.ok(held&&!held.writableEnded,'receipt observed before fake model returned')
      assert.equal(r.activeAtReceipt,true)
      send(held)
      await harness.client.request('session/wait',{sessionId:rootId},5000)
    }else if(stage==='verify'){
      await nap(700);assert.equal(total,2,'no extra request on same advanced time')
    }else assert.equal(total,1)
    await harness.close();harness=undefined
  }
  assert.equal(denials,0)
  console.log(JSON.stringify({ok:true,lockedSDK:true,processRestarts:2,syntheticHTTP:total,durableReceiptWhileModelHeld:true,evidence,realAPI:0,devices:0}))
}finally{
  for(const r of active)r.destroy()
  try{await harness?.close()}finally{
    server.closeAllConnections();await new Promise(r=>server.close(r))
    await rm(home,{recursive:true,force:true})
  }
}
