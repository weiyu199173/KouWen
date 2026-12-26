// Actual official alpha.1 SessionController, AgentLoop, LlmAdapter, scoped tools.
// Synthetic generated RGB only. No real desktop, credential, provider or raw
// attachment. This is cross-language test plumbing, NOT a production protocol.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {createInterface} from 'node:readline'
import {mkdtempSync,rmSync,realpathSync} from 'node:fs'
import {join} from 'node:path'
import {tmpdir} from 'node:os'
import {inflateSync} from 'node:zlib'
const [repo]=process.argv.slice(2)
assert.ok(repo&&realpathSync(repo)===repo)
const require=createRequire(import.meta.url),cp=require('node:child_process'),
  net=require('node:net'),tls=require('node:tls'),dns=require('node:dns'),dgram=require('node:dgram')
const nativeSpawn=cp.spawn
const env={PATH:'/usr/bin:/bin',LANG:'C.UTF-8'}
const dir=mkdtempSync(join(tmpdir(),'kw-official-vision-agent-'))
let blocked=0
const deny=()=>{blocked++;throw Error('external fixture action denied')}
for(const k of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])cp[k]=deny
net.Socket.prototype.connect=deny;net.connect=deny;net.createConnection=deny;tls.connect=deny;net.Server.prototype.listen=deny
dgram.createSocket=deny
for(const k of Object.keys(dns))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns[k]==='function')dns[k]=deny
for(const k of Object.keys(dns.promises))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns.promises[k]==='function')dns.promises[k]=deny
globalThis.fetch=deny;syncBuiltinESMExports()
const {Context}=await import('@deepseek-ai/cordis')
const {mountAgentLoopTestDependencies,mountAgentLoopTestHarness}=await import('@deepseek-ai/dsh-agent-loop-testkit')
const {LlmAdapter}=await import('@deepseek-ai/dsh-llm')
const {SessionController}=await import('@deepseek-ai/dsh-api-session-controller')
const {defineTool}=await import('@deepseek-ai/dsh-tools')
const {SessionCommandController}=await import('./controller-src/commands.ts')
const {ApiSessionAgentController}=await import('./controller-src/agent.ts')
const {default:AttachmentStore}=await import('@deepseek-ai/dsh-attachment')
const {default:FileUploads}=await import('@deepseek-ai/dsh-client-file-upload')
const briefing=require(join(repo,'desktop/pet/web/task-briefing.js'))
const provider='owned-visual-fixture',model='fictional-visual-adapter'
const ctx=new Context(),plans=new Map(),results=[]
let n=0,streams=0,toolCalls=0
const colorMap={红色:[204,41,52],蓝色:[43,98,208],绿色:[55,180,81]}
const name='kouwen_owned_visual_proposal'
// Decode the real PNG produced by ForegroundScreen's owned fictional backend.
// Input deliberately limited to RGB8, no interlace, exact fixed fixture size.
// No screenshot library, network, fixed target coordinates or desktop API.
function decodeOwnedPng(encoded,width,height){
  assert.equal(width,96);assert.equal(height,68);assert.ok(typeof encoded==='string'&&encoded.length<16384)
  const b=Buffer.from(encoded,'base64');assert.equal(b.subarray(0,8).toString('hex'),'89504e470d0a1a0a')
  let pos=8,header=false,end=false;const chunks=[]
  while(pos+12<=b.length){
    const len=b.readUInt32BE(pos),tag=b.toString('ascii',pos+4,pos+8);assert.ok(pos+12+len<=b.length)
    const data=b.subarray(pos+8,pos+8+len);pos+=12+len
    if(tag==='IHDR'){assert.equal(len,13);assert.equal(data.readUInt32BE(),width);assert.equal(data.readUInt32BE(4),height);
      assert.deepEqual([...data.subarray(8)],[8,2,0,0,0]);header=true}
    else if(tag==='IDAT')chunks.push(data)
    else if(tag==='IEND'){end=true;break}
    else throw Error('unexpected synthetic PNG chunk')
  }
  assert.ok(header&&end&&pos===b.length)
  const raw=inflateSync(Buffer.concat(chunks),{maxOutputLength:(width*3+1)*height}),output=Buffer.alloc(width*height*3)
  assert.equal(raw.length,(width*3+1)*height)
  const paeth=(a,b,c)=>{const p=a+b-c,aa=Math.abs(p-a),bb=Math.abs(p-b),cc=Math.abs(p-c);return aa<=bb&&aa<=cc?a:bb<=cc?b:c}
  for(let y=0;y<height;y++){
    const f=raw[y*(width*3+1)];assert.ok(f<=4)
    for(let j=0;j<width*3;j++){
      const i=y*width*3+j,a=j>=3?output[i-3]:0,up=y?output[i-width*3]:0,c=y&&j>=3?output[i-width*3-3]:0
      output[i]=(raw[y*(width*3+1)+1+j]+[0,a,up,Math.floor((a+up)/2),paeth(a,up,c)][f])&255
    }
  }
  raw.fill(0);b.fill(0)
  return output
}
function pointFromPixels(frame,goal){
  const choice=Object.keys(colorMap).filter(c=>goal.includes(c));assert.equal(choice.length,1)
  const rgb=colorMap[choice[0]],pixels=frame.pixels
  let sx=0,sy=0,count=0
  for(let y=0;y<68;y++)for(let x=0;x<96;x++){const p=(y*96+x)*3
    if(pixels[p]===rgb[0]&&pixels[p+1]===rgb[1]&&pixels[p+2]===rgb[2]){sx+=x;sy+=y;count++}}
  assert.ok(count>200)
  return {x:Math.floor(sx/count),y:Math.floor(sy/count)}
}
const textChunk=async function*(text){
  yield {type:'block-start',index:0,blockType:'text'}
  yield {type:'text-delta',index:0,text}
  yield {type:'block-end',index:0,block:{type:'text',text}}
  yield {type:'finish',reason:{kind:'stop'}}
}
function wipe(p){if(p.frame){p.frame.pixels.fill(0);p.frame=null}}
class FixtureAdapter extends LlmAdapter{
  async resolveModel(provider,model){return{provider,id:model,name:model,defaultMaxTokens:1024,inputModalities:['text','image'],
    reasoning:{efforts:[{id:'off',name:'off'}],defaultEffort:'off'}}}
  async *stream(req){
    streams++;const p=plans.get(req.sessionId);assert.ok(p)
    assert.equal(req.provider,provider);assert.equal(req.model,model);assert.equal(req.sessionId,p.agent.session.id)
    assert.ok(!JSON.stringify(req.messages).includes('iVBORw0KGgo'))
    const persistedImage=req.messages.flatMap(m=>m.content).some(b=>b.type==='image'||b.type==='file')
    assert.equal(persistedImage,false)
    p.calls++
    if(p.step===0){assert.ok(JSON.stringify(req.messages).includes(p.goal));assert.equal(req.tools?.length??0,0)
      yield*textChunk('需要先查看本次明确选定的测试窗口。');return}
    if(p.step===1&&p.calls===1){
      assert.ok(p.frame&&req.tools.some(t=>t.name===name))
      // Request-only local adapter consumes ACTUAL current pixels, not
      // history, fake durable ref, model-supplied bytes or a fixed position.
      const xy=pointFromPixels(p.frame,p.goal);p.chosen=xy;wipe(p)
      yield {type:'block-start',index:0,blockType:'tool-call'}
      yield {type:'block-end',index:0,block:{type:'tool-call',id:'owned-proposal-'+n,name,
        arguments:JSON.stringify({...xy,action:'click',evidence:'matches requested color in current pixels',expected:'selected color changes to white'})}}
      yield {type:'finish',reason:{kind:'tool-calls'}};return
    }
    if(p.step===1){
      assert.equal(p.calls,2);assert.ok(p.proposal)
      const tool=req.messages.filter(m=>m.role==='tool'&&String(m.toolCallId)==='owned-proposal-'+n)
      assert.equal(tool.length,1);assert.ok(JSON.stringify(tool[0]).includes('private_proposal_ready'))
      yield*textChunk('已提出本次单步坐标，等待原本机许可。');return
    }
    assert.equal(p.step,2);assert.equal(p.calls,1);assert.ok(p.frame&&p.chosen)
    assert.equal(req.tools?.length??0,0)
    const pos=(p.chosen.y*96+p.chosen.x)*3
    assert.deepEqual([...p.frame.pixels.subarray(pos,pos+3)],[245,245,245])
    wipe(p);p.verifiedPixel=true
    yield*textChunk('新画面显示目标方块已变白；仍需用户核对真实任务。')
  }
}
try{
  await mountAgentLoopTestDependencies(ctx,{systemPrompt:{includeHarnessIdentity:false,includeRuntimeContext:false,personaPrefix:'隔离虚构视觉试验'}})
  ctx.llm.registerAdapter([provider],new FixtureAdapter())
  const harness=await mountAgentLoopTestHarness(ctx)
  const attachments=Object.create(AttachmentStore.prototype)
  const uploads=Object.assign(Object.create(FileUploads.prototype),{stagedFiles:new WeakMap()})
  const cc={effect:ctx.effect.bind(ctx),agents:ctx.agents,sessions:ctx.sessions,sessionProjections:ctx.sessionProjections,
    attachments,fileUploads:uploads,typertGateway:{getPendingRemoteEvents(){return []}},invocation:{peer:{principal:{kind:'owner'}}}}
  const api=new ApiSessionAgentController(cc),commands=new SessionCommandController(cc,api,dir),receiver={ctx:cc,commands}
  const prompt=(request,sig)=>SessionController.prototype.prompt.call(receiver,request,sig)
  // A few independent actual original tasks with different goals and positions.
  // The fixture decision is synthetic color selection, NOT real model quality.
  for(const [goal,seed,cancel,wanted] of [['请选择红色方块',169,false,'red'],['请选择蓝色方块',542,false,'blue'],['请选择绿色方块',783,true,'green']]){
    n++
    const sid='session-'+String(n).padStart(32,'0')
    const agent=await harness.create(sid,{provider,model,reasoningEffort:'off',maxTokens:1024},{cwd:dir})
    const plan={agent,goal,calls:0,step:0,frame:null,proposal:null,chosen:null,verifiedPixel:false}
    plans.set(sid,plan)
    const child=nativeSpawn('/usr/bin/python3',['-B','-E','-s','-m','desktop.qa.official_owned_visual_scope',
      '--fictional-only','--goal',goal,'--seed',String(seed),...(cancel?['--cancel']:[])],{cwd:repo,env,stdio:['pipe','pipe','pipe']})
    const closed=new Promise((resolve,reject)=>{child.once('error',reject);child.once('close',resolve)})
    const lines=createInterface({input:child.stdout,crlfDelay:Infinity});let stderr=''
    child.stderr.on('data',d=>{if(stderr.length<4096)stderr+=d.toString().slice(0,4096-stderr.length)})
    const timer=setTimeout(()=>child.kill(),22000)
    const write=value=>child.stdin.write(JSON.stringify(value)+'\n')
    let binding=null,result=null,disposeTool=null
    async function actualPrompt(requestId,text){
      plan.calls=0
      const before=agent.session.seq
      const r=await prompt({sessionId:sid,requestId,mode:'queue',content:[{type:'text',text}]},AbortSignal.timeout(6000))
      assert.equal(r.accepted,true);await agent.whenIdle()
      const events=agent.session.snapshotEvents(before)
      assert.equal(events.filter(e=>e.type==='user/message'&&e.data?.source?.rpcId===requestId).length,1)
      assert.equal(events.filter(e=>e.type==='turn/end'&&e.data?.reason?.kind==='completed').length,1)
      const terminal=events.filter(e=>e.type==='assistant/message'&&e.data?.message?.source?.provider===provider).at(-1)
      assert.ok(terminal);return terminal.data.message.content.filter(b=>b.type==='text').map(b=>b.text).join('')
    }
    try{
      for await(const line of lines){
        assert.ok(line.length<24000);const item=JSON.parse(line)
        if(item.kind==='original_goal'){
          assert.equal(binding,null);assert.equal(item.goal,goal)
          binding={taskId:item.taskId,revision:item.revision,requestId:item.requestId}
          assert.match(binding.taskId,/^[0-9a-f]{32}$/);assert.equal(binding.revision,1)
          const reply=await actualPrompt(binding.requestId,goal)
          assert.match(reply,/查看/)
          write({kind:'original_reply',sessionId:sid,text:reply})
        }else if(item.kind==='current_frame'){
          assert.ok(binding&&Object.keys(binding).every(k=>binding[k]===item[k]))
          assert.equal(item.sessionId,sid);assert.equal(item.goal,goal)
          assert.equal(item.step,plan.step+1);assert.ok(item.step<=2)
          assert.equal(plan.frame,null)
          plan.step=item.step;plan.frame={pixels:decodeOwnedPng(item.png,item.width,item.height)}
          // The initial original user goal stays in this one official Session.
          // The next host-internal text marks a reviewed continuation snapshot.
          // This test-only adapter provides private frame bytes at stream-time,
          // not by overwriting an AgentLoop request or saving an image block.
          if(plan.step===1){
            const definition=defineTool({name,description:'Propose exactly one click for the current owned test window; no device action here.',
              parameters:{action:{type:'string',required:true},x:{type:'number',required:true},y:{type:'number',required:true},
                evidence:{type:'string',required:true},expected:{type:'string',required:true}},
              output:{schema:{type:'string'},render:(_args,value)=>[{type:'text',text:value}]},
              execute(args,exec){
                assert.equal(exec.agent,agent);assert.equal(exec.definition,definition)
                assert.ok(exec.toolStep.declares(definition));assert.equal(exec.parent,undefined);assert.equal(exec.host,undefined)
                assert.ok(!exec.signal.aborted&&plan.step===1&&!plan.proposal&&plan.chosen&&args.action==='click')
                assert.equal(args.x,plan.chosen.x);assert.equal(args.y,plan.chosen.y)
                plan.proposal={...args};toolCalls++;return 'private_proposal_ready'
              }})
            disposeTool=agent.ctx.tools.register(definition)
            await actualPrompt(String(n).padStart(12,'0')+'0'.repeat(11)+'1','继续本次已明确授权的虚构窗口目标，请基于当前请求画面提出一步。')
            assert.ok(plan.proposal&&!plan.frame)
            disposeTool();disposeTool=null
            write({kind:'decision',step:1,decision:plan.proposal})
          }else{
            const reply=await actualPrompt(String(n).padStart(12,'0')+'0'.repeat(11)+'2','本次原窗口实际新帧已取得，请核对上一步结果，不再提出输入。')
            assert.ok(plan.verifiedPixel&&reply.includes('变白'))
            write({kind:'decision',step:2,decision:{action:'ask',evidence:'synthetic current target pixel independently changed',expected:'no further input'}})
          }
        }else if(item.kind==='result'){
          assert.equal(result,null);result=item
        }else throw Error('unexpected owned fixture response')
      }
      assert.equal(await closed,0,stderr)
      assert.ok(result);assert.equal(result.cancelled,cancel)
      assert.equal(result.submissions,cancel?0:1);assert.equal(result.modelSteps,cancel?1:2)
      assert.equal(result.persistentImages,0)
      if(!cancel){
        assert.equal(result.selected,wanted)
        assert.equal(result.observation.dshPreview.taskId,binding.taskId)
        const model=briefing.create()
        model.ingest(result.observation,{scope:'test-only',sequence:1},0)
        const card=model.view(0).visible[0]
        assert.equal(card.taskId,binding.taskId);assert.equal(card.revision,binding.revision)
        assert.equal(card.summary,'操作已提交，结果还需核对。');assert.equal(card.fixed,true)
      }
      const events=agent.session.snapshotEvents(0)
      assert.equal(events.filter(e=>e.type==='tool/result').length,1)
      assert.ok(!JSON.stringify(events).includes('iVBORw0KGgo'))
      results.push({selected:result.selected??null,submissions:result.submissions,newFrame:plan.verifiedPixel,
        cancelled:cancel,point:plan.chosen,originalTask:true,actualSameSession:true,receiptBubble:!cancel})
    }finally{
      clearTimeout(timer);disposeTool?.();wipe(plan)
      lines.close();child.stdin.end();if(child.exitCode===null)child.kill()
      await closed.catch(()=>{})
    }
  }
  assert.equal(blocked,0);assert.equal(toolCalls,3)
  assert.notDeepEqual(results[0].point,results[1].point)
  console.log(JSON.stringify({actualOfficialController:true,actualAgentLoop:true,actualToolCalls:toolCalls,
    syntheticModelStreams:streams,cases:results,actualDevice:0,externalModel:0,rawAttachment:0,blocked}))
}finally{await ctx.fiber.dispose();rmSync(dir,{recursive:true,force:true})}
