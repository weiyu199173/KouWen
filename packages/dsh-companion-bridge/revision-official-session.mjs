// MIT. The private two-final official Desktop task conductor. No other
// Agent/Workspace, no reinterpretation of source text as typed input.
// Existing P7 does not construct this object without the new explicit mode.
import {attachRevisionRuntime} from './revision-runtime.mjs'
import {revisionSpeechOffer,revisionTaskOffer,revisionOnsetOffer} from './revision-speech-contract.mjs'
import {exact} from './contract.mjs'
const fail=()=>{throw Error('KOUWEN_REVISION_OFFICIAL_DENIED')}
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b)

export function revisionOfficialSession({ctx,agent,taskId,batchId,secret,deadline,signal,current,checkRoute,fenceIntact,speechObserved}){
  if(typeof speechObserved!=='function'||!/^[a-f0-9]{32}$/.test(batchId??'')||!/^[a-f0-9]{64}$/.test(secret??''))fail()
  const owner={},proofs=new Map(),records=[]
  let onsetProof=null,closed=false
  const scopeCurrent=()=>!closed&&!signal.aborted&&current()===true
  const runtime=attachRevisionRuntime({ctx,agent,taskId,owner,deadline,signal,current:scopeCurrent,checkRoute,fenceIntact,
    onsetCurrent:(proof,s)=>proof===onsetProof&&s.taskId===taskId&&s.revision===1&&s.sessionId===agent.session.id,
    finalCurrent:(proof,s)=>proofs.has(proof)&&same(proofs.get(proof),s)&&speechObserved(proof.speech,proof.final)===true})
  function close(){closed=true;runtime.close();proofs.clear()}
  function take(record){
    if(!scopeCurrent()||!exact(record,['kind','speech','final','task']))return null
    const revision=records.length+1
    if(revision>2||record.kind!==(revision===1?'first':'second')||revision===2&&!onsetProof)return null
    const prior=records[0]?.speech.speech
    const context={batchId,taskId,revision,...revision===2?{epoch:onsetProof.epoch,ordinal:onsetProof.ordinal,
      previousOrdinal:prior.ordinal,previousNonce:prior.nonce,previousRequestId:prior.requestId}:{}}
    const speech=revisionSpeechOffer(record.speech,secret,context)
    const g=speech&&revisionTaskOffer(record.task,secret,speech,record.final)
    if(!g||speechObserved(speech,record.final)!==true)return null
    const proof=Object.freeze({speech,final:Object.freeze({...record.final})})
    proofs.set(proof,{taskId,revision,requestId:g.requestId,goalHash:g.goalHash})
    const ticket=runtime.accept(proof,g,record.final.text)
    if(!ticket){proofs.delete(proof);return null}
    const row=Object.freeze({ticket,speech,grant:g});records.push(row)
    return row
  }
  function onset(raw){
    if(!scopeCurrent()||onsetProof!==null||records.length!==1)return false
    const proof=revisionOnsetOffer(raw,secret,records[0].grant,records[0].speech)
    if(!proof)return false
    onsetProof=proof
    if(runtime.onset(proof))return true
    close();return false
  }
  function owns(row){return records.includes(row)&&scopeCurrent()}
  return Object.freeze({take,onset,dispatch:row=>owns(row)?runtime.dispatch(row.ticket):Promise.resolve(false),
    result:row=>owns(row)?runtime.result(row.ticket):Promise.resolve(null),
    progress:row=>owns(row)?runtime.progress(row.ticket):null,report:runtime.report,close,
    sessionId:agent.session.id})
}
