// Integration probe of the PINNED SDK only. This is not a new production transport.
import test from 'node:test'
import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {createServer} from 'node:http'
import {once} from 'node:events'
import {mkdtemp, rm} from 'node:fs/promises'
import {join} from 'node:path'
import {tmpdir} from 'node:os'
import {DeepSeekHarness} from '@deepseek-ai/dsh-sdk-client'
import {matchReferenceRoles, referenceLegend, type Role, type PairEvidence} from '../reference-pair.ts'

// Two distinct, equal-sized solid synthetic 8x8 swatches. No screenshots or microphones.
const history=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAEklEQVR4nGP8z4AdMOEQH6QSAM1BAQ/oQeJvAAAAAElFTkSuQmCC','base64')
const current=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAIAAABLbSncAAAAFElEQVR4nGNkYPjPgA0wYRUdtBIAy0MBD1YkjLoAAAAASUVORK5CYII=','base64')
const hash=(b: Uint8Array)=>createHash('sha256').update(b).digest('hex')
const origin={}
const expected=[{origin,ordinal:2,role:'speaking' as Role,pngSha256:hash(history)}, {origin,ordinal:4,role:'current' as Role,pngSha256:hash(current)}]
const samples=[{origin,ordinal:2,role:'speaking' as Role,png:history},{origin,ordinal:4,role:'current' as Role,png:current}]
const ctx={origin,expected,stillCurrent:()=>true}

test('local receipt needs both independently expected sources in order; no images or capability in the receipt',()=>{
  assert.deepEqual(matchReferenceRoles(ctx,samples),{speaking:2,current:4})
  for (const [e,s] of [
    [expected.slice(1), samples], [expected,samples.slice(1)], [expected,[...samples,samples[1]]],
    [expected,[samples[1],samples[0]]], [expected,[{...samples[0],png:current}, samples[1]]],
    [expected,[samples[0],{...samples[1],origin:{}}]], [expected,[samples[0],{...samples[1],ordinal:2}]],
    [[{...expected[0],origin:{}},expected[1]],samples], [[{...expected[0],ordinal:4},expected[1]],samples],
    [expected,[{...samples[0],png:Buffer.alloc(2*1024*1024+1)},samples[1]]],
  ] as const) assert.equal(matchReferenceRoles({...ctx,expected:e},s),null)
  let n=0; assert.equal(matchReferenceRoles({...ctx,stillCurrent:()=>++n===1},samples),null)
  for(const stillCurrent of [()=>false,()=>{throw Error('retired')}])
    assert.equal(matchReferenceRoles({...ctx,stillCurrent},samples),null)
})

for (const fallback of [false,true]) test('two SDK images retain original order at loopback receiver, inline='+fallback, {timeout:40000},async t=>{
  const uploads=new Map<string,string>(); const seen:string[][]=[]; const texts:string[][]=[]; const routes:string[]=[]
  let failure:unknown
  const server=createServer(async(req,res)=>{ try{
    const path=new URL(req.url??'/', 'http://127.0.0.1').pathname
    assert.equal(req.method,'POST'); routes.push(path)
    const chunks:Buffer[]=[];for await(const c of req) chunks.push(c)
    const body=Buffer.concat(chunks)
    if(path.endsWith('/files')){
      const form=await new Response(new Uint8Array(body),{headers:{'content-type':req.headers['content-type']??''}}).formData()
      const file=form.get('file'); assert.ok(file instanceof File); assert.ok(['image/png','image/webp'].includes(file.type),file.type)
      const digest=hash(new Uint8Array(await file.arrayBuffer()));const id='file_fixture_'+routes.length
      uploads.set(id,digest)
      if(fallback){res.writeHead(404).end();return}
      res.writeHead(200,{'content-type':'application/json'}).end(JSON.stringify({id,type:'file',mime_type:file.type,size_bytes:file.size,created_at:new Date().toISOString(),filename:file.type==='image/png'?'fixture.png':'fixture.webp'}));return
    }
    assert.ok(path.endsWith('/messages')); const request=JSON.parse(body.toString());assert.deepEqual(request.tools??[],[])
    assert.equal(request.messages.length,1);assert.equal(request.messages[0].role,'user')
    const ids:string[]=[]; const prompt:string[]=[]
    for(const block of request.messages[0].content){
      if(block.type==='text'){prompt.push(block.text); continue}
      assert.equal(block.type,'image')
      if(fallback){assert.equal(block.source.type,'base64');assert.ok(['image/png','image/webp'].includes(block.source.media_type),block.source.media_type);ids.push(hash(Buffer.from(block.source.data,'base64')))}
      else {assert.equal(block.source.type,'file');const found=uploads.get(block.source.file_id);assert.ok(found);ids.push(found)}
    }
    seen.push(ids);texts.push(prompt)
    const events=[{type:'message_start',message:{id:'msg_fixture',model:'deepseek-flash',usage:{input_tokens:1,output_tokens:0}}},
      {type:'content_block_start',index:0,content_block:{type:'text',text:''}}, {type:'content_block_delta',index:0,delta:{type:'text_delta',text:'只观察'}},
      {type:'content_block_stop',index:0},{type:'message_delta',delta:{stop_reason:'end_turn'},usage:{output_tokens:1}},{type:'message_stop'}]
    res.writeHead(200,{'content-type':'text/event-stream'});for(const e of events)res.write(`event: ${e.type}\ndata: ${JSON.stringify(e)}\n\n`);res.end()
  }catch(e){failure??=e;res.writeHead(400).end()}})
  server.listen(0,'127.0.0.1');await once(server,'listening');t.after(()=>{server.close();server.closeAllConnections()})
  const address=server.address();assert.ok(address&&typeof address!=='string')
  const port=address.port
  async function measured(text:string, images:Buffer[]){
    // Isolate the three trials; a reference from either single-image control may not
    // satisfy the pair by cache/session reuse. The receiver still matches actual bytes.
    const home=await mkdtemp(join(tmpdir(),'kw-reference-pair-'))
    const harness=new DeepSeekHarness({profile:'sdk-minimal',patches:[join(import.meta.dirname,'../desktop.patch.yml')],cwd:home,processCwd:home,dshHome:home,approvalRequests:true,model:'deepseek-flash',
      env:{HOME:home,USERPROFILE:home,TEMP:home,TMP:home,TMPDIR:home,PATH:process.env.PATH,SystemRoot:process.env.SystemRoot,
        DEEPSEEK_API_KEY:'offline-fixture',DEEPSEEK_BASE_URL:`http://127.0.0.1:${port}`}})
    try {
      harness.client.start();harness.client.onRequest(async()=>({outcome:'rejected'}))
      const result=await harness.session().run([{type:'text',text},...images.map(png=>({type:'image' as const,mimeType:'image/png' as const,data:png.toString('base64')}))]);if(failure)throw failure
      assert.equal(result.finishReason,'completed');assert.equal(result.finalResponse,'只观察')
    } finally {try{await harness.close()}finally{await rm(home,{recursive:true,force:true})}}
  }
    // Ground truth from separate one-image sessions: don't learn role order from the pair itself.
    await measured('单图独立对照甲',[history]); await measured('单图独立对照乙',[current]);assert.notDeepEqual(seen[0],seen[1])
    const tryPair=async(e:PairEvidence,s:typeof samples)=>{
      if(matchReferenceRoles(e,s)===null)return false
      await measured(referenceLegend,s.map(x=>x.png));return true
    }
    const pre=routes.length
    assert.equal(await tryPair({...ctx,expected:expected.slice(1)},samples),false)
    assert.equal(await tryPair({...ctx,stillCurrent:()=>false},samples),false)
    assert.equal(await tryPair(ctx,[samples[0],{...samples[1],origin:{}}]),false)
    assert.equal(routes.length,pre)
    assert.equal(await tryPair(ctx,samples),true)
    assert.deepEqual(seen.map(v=>v.length),[1,1,2]); assert.deepEqual(seen[2],[seen[0][0],seen[1][0]])
    assert.ok(texts[2].some(s=>s.includes(referenceLegend)));assert.equal(routes.filter(p=>p.endsWith('/messages')).length,3)
    assert.equal(routes.slice(pre).filter(p=>p.endsWith('/files')).length,2)
    assert.equal(routes.slice(pre).filter(p=>p.endsWith('/messages')).length,1)
})
