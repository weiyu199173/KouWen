import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash,createHmac} from 'node:crypto'
import {verifyRootVisualGrant,verifyVisionBody} from './root-visual-carrier.mjs'
const hash=s=>createHash('sha256').update(s).digest('hex')
const key='a'.repeat(64),goal='fictional selected window',png='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jTt0AAAAASUVORK5CYII='
const payload=(history=[])=>JSON.stringify({model:'deepseek-flash',response_format:{type:'json_object'},messages:[{role:'system',content:'fictional original instructions'},
 {role:'user',content:[{type:'text',text:JSON.stringify({goal,width:1,height:1,monotonicSeconds:4321,history,historyPixelSize:[1,1]})},{type:'image_url',image_url:{url:'data:image/png;base64,'+png,detail:'original'}}]}],reasoning_effort:'none',max_tokens:1024})
const grant=(body,ordinal=1)=>{const g={kind:'root-visual',nonce:'1'.repeat(64),requestId:'2'.repeat(24),taskId:'3'.repeat(32),revision:1,rootRequestId:'4'.repeat(24),inputHash:'5'.repeat(64),goalHash:hash(goal),ordinal,bodyHash:hash(body)}
 return {...g,mac:createHmac('sha256',Buffer.from(key,'hex')).update(JSON.stringify(['kouwen-root-visual-grant-v1',...Object.values(g)])).digest('hex')}}
test('actual same root input, revision, task, ordinal and in-memory body hash signed',()=>{
 const b=payload(),g=grant(b)
 assert.ok(verifyRootVisualGrant(g,key));assert.ok(verifyVisionBody(b,g))
 for(const k of ['nonce','requestId','taskId','rootRequestId','goalHash','bodyHash','inputHash'])assert.equal(verifyRootVisualGrant({...g,[k]:'f'.repeat(g[k].length)},key),null)
 assert.equal(verifyRootVisualGrant({...g,ordinal:2},key),null)
 assert.equal(verifyRootVisualGrant({...g,revision:2},key),null)
 assert.equal(verifyRootVisualGrant({...g,rawImage:'no raw image on disk'},key),null)
 assert.equal(verifyVisionBody(b+' ',g),null)
 const extra=JSON.stringify({...JSON.parse(b),tools:[]});assert.equal(verifyVisionBody(extra,grant(extra)),null)
 const wrong=JSON.parse(b);wrong.messages[1].content[1].image_url.url='https://example.org/other.png';const bad=JSON.stringify(wrong)
 assert.equal(verifyVisionBody(bad,grant(bad)),null)
})
test('current bounded selected-window successor accepts independent observed history only',()=>{
 const b=payload([{submitted:{action:'click',x:0,y:0},pixelsChanged:true,verified:false}])
 assert.ok(verifyVisionBody(b,grant(b,2)))
 assert.equal(verifyVisionBody(b,grant(b,1)),null)
 const lied=payload([{submitted:{action:'click',x:0,y:0},pixelsChanged:true,verified:true}]);assert.equal(verifyVisionBody(lied,grant(lied,2)),null)
})
