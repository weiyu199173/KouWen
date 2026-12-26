// MIT. Actual private pair and original official ASR provider to a controlled
// official session-receipt substitute, NOT an actual official model/session.
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
import {createConnection} from 'node:net'
import {once} from 'node:events'
import {setTimeout as sleep} from 'node:timers/promises'
import {join} from 'node:path'
import {readSpeechGrant} from '../../packages/dsh-companion-bridge/speech-contract.mjs'
import {runSpeechChannel} from '../../packages/dsh-companion-bridge/speech-bridge.mjs'
import {signedGrant,readyProof,goal} from '../../packages/dsh-companion-bridge/contract.mjs'
import {runOfficialSpeechFixture} from './official_speech_provider_probe.mjs'

async function waitFor(fn){
  for(let n=0;n<500;n++){const r=await fn();if(r)return r;await sleep(30)}
  throw Error('fixture scope expired')
}
async function readLine(socket){
  let data=Buffer.alloc(0)
  for await(const b of socket.iterator({destroyOnReturn:false})){data=Buffer.concat([data,b]);if(data.length>24576)throw Error('fixture receipt bound')
    const end=data.indexOf(10);if(end>=0){assert.equal(end,data.length-1);return JSON.parse(data.subarray(0,end).toString('utf8'))}}
  throw Error('fixture disconnect')
}
async function main(){
  const root=process.argv[2],modules=process.argv[3],mode=process.argv[4],secret=process.env.KOUWEN_TEST_PAIR_SECRET
  assert.ok(process.argv.length===5||process.argv.length===6);assert.ok(['complete','withdraw'].includes(mode))
  const version=process.argv[5]??'0.4.0-alpha.1'
  const g=await waitFor(()=>readSpeechGrant(root,secret))
  let receipt
  const ctrl=new AbortController()
  let resultHash=null
  try{
    resultHash=await runSpeechChannel(g,secret,join(root,'speech.sock'),ctrl,async scope=>{
      receipt=await runOfficialSpeechFixture(modules,mode==='withdraw'?'scoped_withdraw':'scoped_complete',scope.audio,scope.signal,null,false,version)
      assert.equal(receipt.ownedPosts,1);assert.equal(receipt.validated,1);assert.equal(receipt.realProvider,0)
      if(mode==='withdraw'){assert.equal(receipt.returned,false);throw Error('fixture withdrew')}
      return receipt.transcript
    })
  }catch(e){
    if(mode!=='withdraw'||receipt?.returned!==false)throw e
    process.stdout.write(JSON.stringify({actualASR:1,actualModel:0,officialTaskSubstitute:0,withdrawn:true,real:0})+'\n')
    return
  }
  assert.equal(mode,'complete');assert.ok(resultHash)
  const task=await waitFor(async()=>{try{return signedGrant(JSON.parse(await readFile(join(root,'grant.json'),'utf8')),secret)}catch{return null}})
  assert.equal(task.goalHash,resultHash)
  const socket=createConnection({path:join(root,'bridge.sock')});await once(socket,'connect')
  const ids={taskId:task.taskId,revision:task.revision,requestId:task.requestId}
  const emit=value=>socket.write(JSON.stringify(value)+'\n')
  emit({kind:'ready',...ids,nonce:task.nonce,protocol:'kouwen-text-v2',proof:readyProof(secret,task)})
  assert.equal(goal(task,await readLine(socket)),receipt.transcript)
  const scoped={...ids,sessionId:'session-'+'b'.repeat(32)}
  emit({kind:'session',...scoped});emit({kind:'progress',...scoped,stage:'input_accepted'});emit({kind:'progress',...scoped,stage:'model_step'})
  emit({kind:'answer',...scoped,text:'合成官方会话答复。',actualTerminal:true,queueIdleKnown:true,modelPosts:1})
  const done=once(socket,'finish');socket.end();await done;socket.destroy()
  process.stdout.write(JSON.stringify({actualASR:1,actualModel:0,officialTaskSubstitute:1,exactGoalHash:true,real:0})+'\n')
}
try{await main()}catch{process.stdout.write('{"fixtureFailed":true,"real":0}\n');process.exitCode=2}
