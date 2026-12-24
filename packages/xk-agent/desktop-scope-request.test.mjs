/** Locked official SDK tool registration/dispatch/results over owned 127.
 * Synthetic model chooses its tool by scenario, never by Host input words.
 * No screen, input, real provider, microphone, or OS operation. */
import test from 'node:test'
import assert from 'node:assert/strict'
import {createServer} from 'node:http'
import {once} from 'node:events'
import {propose,withSession} from './agent.ts'
import {REQUEST_TOOL,REQUEST_ACK} from './desktop-scope-request.mjs'

function reply(res,block,serial){
  const tool=block.type==='tool_use'
  const rows=[{type:'message_start',message:{id:'msg_request_fixture_'+serial,model:'deepseek-flash',usage:{input_tokens:2,output_tokens:0}}},
    {type:'content_block_start',index:0,content_block:tool?{...block,input:{}}:{type:'text',text:''}},
    {type:'content_block_delta',index:0,delta:tool?{type:'input_json_delta',partial_json:JSON.stringify(block.input)}:{type:'text_delta',text:block.text}},
    {type:'content_block_stop',index:0},{type:'message_delta',delta:{stop_reason:tool?'tool_use':'end_turn'},usage:{output_tokens:2}},
    {type:'message_stop'}]
  res.writeHead(200,{'content-type':'text/event-stream'})
  for(const row of rows)res.write('event: '+row.type+'\ndata: '+JSON.stringify(row)+'\n\n')
  res.end()
}
async function exercise(mode,goal){
  let calls=0,root,matchedAck=false,problems=[]
  const server=createServer(async(req,res)=>{
    try{
      assert.equal(req.method,'POST');assert.equal(req.url,'/v1/messages')
      assert.equal(req.headers['x-api-key'],'offline-fixture')
      assert(++calls<=2)
      const chunks=[];let bytes=0
      for await(const chunk of req){bytes+=chunk.length;assert(bytes<=131072);chunks.push(chunk)}
      const body=JSON.parse(Buffer.concat(chunks).toString())
      assert.equal(body.model,'deepseek-flash');assert.equal(body.max_tokens,512);assert.equal(body.thinking?.type,'disabled')
      assert.deepEqual(body.tools.map(t=>t.name),[REQUEST_TOOL])
      assert(body.messages.every(m=>Array.isArray(m.content)&&m.content.every(c=>!['image','document'].includes(c.type))))
      const sid=req.headers['x-deepseek-harness-session-id']
      assert.equal(typeof sid,'string')
      if(calls===1){
        root=sid;assert.equal(body.messages[0].content[0].text,'用户目标\n'+goal)
        if(mode==='direct')return reply(res,{type:'text',text:'本机文字自述：request_desktop_scope operate（未调用）'},calls)
        const input=mode==='invalid'?{need:'operate',coordinate:[1,2]}:{need:mode==='observe'?'observe':'operate'}
        return reply(res,{type:'tool_use',id:'toolu_scope_fixture_1',name:mode==='unknown'?'not_a_registered_tool':REQUEST_TOOL,input},calls)
      }
      assert.equal(sid,root)
      const bodyResult=body.messages.flatMap(m=>m.content).find(c=>c.type==='tool_result')
      assert(bodyResult);assert.equal(bodyResult.tool_use_id,'toolu_scope_fixture_1')
      const rendered=typeof bodyResult.content==='string'?bodyResult.content:JSON.stringify(bodyResult.content)
      assert(rendered.includes(REQUEST_ACK));matchedAck=true
      reply(res,{type:'text',text:'合成本机范围请求后文字建议；没有执行电脑操作。'},calls)
    }catch(e){
      problems.push(String(e?.message??'fixture refused'))
      if(!res.headersSent)res.writeHead(409,{'content-type':'application/json'})
      res.end(JSON.stringify({error:{message:'fixture refused'}}))
    }
  })
  server.listen(0,'127.0.0.1');await once(server,'listening')
  const opts={signal:new AbortController().signal,apiKey:'offline-fixture',testPort:server.address().port,scopeRequestFixture:true}
  try{
    await assert.rejects(propose({...opts,apiKey:'not-the-fixture-key',goal}),/fixture/)
    await assert.rejects(propose({...opts,nativeTextOnly:true,goal}),/scope request/)
    if(mode==='invalid'||mode==='unknown'){
      await assert.rejects(propose({...opts,goal}))
      assert.equal(calls,1);assert.equal(matchedAck,false)
    }else{
      const result=await withSession(opts,async ask=>{
        const answer=await ask(goal)
        await assert.rejects(ask('不允许第二轮自动请求'),/Retired desktop scope request/)
        return answer
      })
      assert.equal(result.kind,'suggestion')
      if(mode==='direct'){assert(!Object.hasOwn(result,'scopeRequest'));assert.equal(calls,1);assert.equal(matchedAck,false)}
      else {assert.equal(result.scopeRequest,mode);assert.equal(calls,2);assert.equal(matchedAck,true)}
    }
    assert.deepEqual(problems,[])
    return {mode,localPosts:calls,actualToolResult:matchedAck}
  }finally{server.closeAllConnections();await new Promise(resolve=>server.close(resolve))}
}
for(const [mode,goal] of [
  ['direct','解释一个普通概念，不预设任务类别'],
  ['observe','帮我理解这张当前界面发生了什么'],
  ['operate','帮我完成我当前的工作安排'],
  ['invalid','自然目标，模型不能扩充范围字段'],
  ['unknown','自然目标，模型不能调用未获准能力']
]){
  test('official desktop request fixture '+mode,{timeout:35000},async()=>console.log(JSON.stringify(await exercise(mode,goal))))
}
