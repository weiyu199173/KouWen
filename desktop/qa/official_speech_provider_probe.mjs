// Explicit owned fixture for the official Desktop ASR service and provider.
// Not installed/exported by the companion package. No real profile, credential,
// microphone, provider target, task/agent or external request may enter it.
import {createHash} from 'node:crypto'
import {readFile,realpath} from 'node:fs/promises'
import {createServer} from 'node:http'
import net from 'node:net'
import dns from 'node:dns'
import dgram from 'node:dgram'
import child from 'node:child_process'
import {syncBuiltinESMExports} from 'node:module'
import {once} from 'node:events'
import {join,isAbsolute} from 'node:path'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
import {transcribeOwnedSpeechFixture} from '../../packages/dsh-companion-bridge/speech-provider.mjs'

const EXPECTED=Object.freeze({
  'dsh-experimental-speech-to-text':'dd096dc7d1fd34e9a8fc6de311a696643f12178d660b48889157793fd18338b9',
  'dsh-speech-to-text-deepseek':'fdb34a77387080adc0e832a34b69a92d5634df35fd5a092a5f38c24efb8bf977',
  'dsh-deepseek-auth':'73bf773e8f9b0f27390b3ae942a9f1823f90c0c80c0b8d4863d4988c33de9669'
})
const TRANSCRIPT='请用一句话形容水面上的月光。' // synthetic receipt, not actual speech recognition
const MAX_PCM=666*960
const digest=b=>createHash('sha256').update(b).digest('hex')
const FIXTURE_RELEASES=Object.freeze({
  '0.4.0-alpha.1':{loader:'fe8ee29a990bf89af0bafc64e37d3a3a25fc94ab6bfcb7837306071d0c59b508'},
  '0.4.0-alpha.2':{loader:'cd24cd9c418f03949d26b3671d999855eab731ecc35bfdd2cccdb0cf3eae1434',
    cordis:'5941791d9e44c93c53f8a41c69401cf9fe34298dbec47cf0e4144df944f99853'}
})
async function verifiedModule(root,name,version){
  assert.ok(Object.hasOwn(FIXTURE_RELEASES,version))
  const release=FIXTURE_RELEASES[version]
  const p=join(root,'@deepseek-ai',name,'lib/index.js')
  assert.equal(await realpath(p),p)
  const b=await readFile(p)
  if(EXPECTED[name])assert.equal(digest(b),EXPECTED[name])
  if(name==='cordis-plugin-loader')assert.equal(digest(b),release.loader)
  if(name==='cordis'&&release.cordis)assert.equal(digest(b),release.cordis)
  return pathToFileURL(p).href
}
async function readWave(){
  const chunks=[];let n=0
  for await(const chunk of process.stdin){
    n+=chunk.length;if(n>MAX_PCM+44)throw Error('fixture WAV bound')
    chunks.push(chunk)
  }
  const wave=Buffer.concat(chunks)
  assert.ok(wave.length>44&&(wave.length-44)%960===0)
  return wave
}
function attachment(req,wav,body){
  assert.equal(req.url,'/v1/tools/asr');assert.equal(req.method,'POST')
  assert.equal(req.headers.authorization,'Bearer offline-fixture-speech')
  const m=/^multipart\/form-data; boundary=(dsh-speech-[a-f0-9-]+)$/.exec(req.headers['content-type'])
  assert.ok(m)
  assert.deepEqual(body,Buffer.concat([
    Buffer.from('--'+m[1]+'\r\nContent-Disposition: form-data; name="file"; filename="recording.wav"\r\nContent-Type: audio/wav\r\n\r\n'),
    wav,Buffer.from('\r\n--'+m[1]+'--\r\n')]))
}
export async function runOfficialSpeechFixture(modules,mode,selectedWave=null,callerSignal=null,installedCompanion=null,loaderMode=false,officialVersion='0.4.0-alpha.1',ordinaryCapacity=false){
  assert.ok(Object.hasOwn(FIXTURE_RELEASES,officialVersion))
  if(ordinaryCapacity)assert.ok(officialVersion==='0.4.0-alpha.2'&&installedCompanion&&loaderMode&&selectedWave)
  const capacity=ordinaryCapacity?4000:666
  assert.ok(isAbsolute(modules)&&await realpath(modules)===modules)
  assert.ok(['complete','withdraw','scoped_complete','scoped_withdraw','scoped_denied'].includes(mode))
  const scoped=mode.startsWith('scoped_'),withdraw=mode.endsWith('withdraw'),deniedMode=mode==='scoped_denied'
  // Fixed bytes from the actual original synthetic Capture proof, on stdin,
  // never a named user audio file. The original official provider validates
  // the WAV header; the substitute checks every one of its actual bytes.
  const wave=selectedWave??await readWave(),frames=(wave.length-44)/960
  assert.ok(Buffer.isBuffer(wave)&&frames>0&&frames<=capacity&&Number.isInteger(frames))
  const expected=Object.keys(EXPECTED)
  const urls={}
  for(const name of [...expected,'cordis'])urls[name]=await verifiedModule(modules,name,officialVersion)
  const ctrl=new AbortController()
  const externalAbort=()=>ctrl.abort()
  callerSignal?.addEventListener('abort',externalAbort,{once:true})
  if(callerSignal?.aborted)ctrl.abort()
  const dispose=[]
  let posts=0,validated=0,blocked=0,fetches=0,connections=0,settled=false,server
  let endpoint=null,port=null
  // Same narrow loopback constraints as the existing official Web QA:
  // actual owned HTTP/TCP only, no alternate DNS, UDP or child process.
  const denied=()=>{blocked++;throw Error('fixture-only secondary effect')}
  const originalConnect=net.Socket.prototype.connect
  net.Socket.prototype.connect=function(...args){
    const opts=Array.isArray(args[0])?args[0][0]:args[0]
    if(port===null||typeof opts!=='object'||opts===null||opts.host!=='127.0.0.1'||
       Number(opts.port)!==port||opts.path!==undefined)return denied()
    connections++;return originalConnect.apply(this,args)
  }
  const lookup=dns.lookup,lookupAsync=dns.promises.lookup
  dns.lookup=function(host,...args){if(host!=='127.0.0.1')return denied();return lookup.call(this,host,...args)}
  dns.promises.lookup=function(host,...args){if(host!=='127.0.0.1')return denied();return lookupAsync.call(this,host,...args)}
  const restores=[]
  for(const layer of [dns,dns.promises])for(const name of Object.keys(layer))
    if((name==='reverse'||name==='lookupService'||name.startsWith('resolve'))&&typeof layer[name]==='function'){const prior=layer[name];restores.push(()=>layer[name]=prior);layer[name]=denied}
  for(const name of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork']){const prior=child[name];restores.push(()=>child[name]=prior);child[name]=denied}
  const originalDgram=dgram.createSocket;dgram.createSocket=denied
  syncBuiltinESMExports()
  const originalFetch=globalThis.fetch
  globalThis.fetch=async(input,init)=>{
    if(typeof input!=='string'||input!==endpoint||init?.method!=='POST'||init.redirect!=='error'||++fetches!==1){
      blocked++;throw Error('fixture-only network')
    }
    return originalFetch(input,init)
  }
  try{
    // Exact published JS matching the previously inspected actual AppImage.
    const {Context,Service}=await import(urls.cordis)
    const {default:SpeechToText}=await import(urls['dsh-experimental-speech-to-text'])
    const {apply}=await import(urls['dsh-speech-to-text-deepseek'])
    const ctx=new Context()
    const speech=new SpeechToText(ctx,{
      defaultProvider:{get:()=> 'deepseek-asr'},autoOrder:['deepseek-asr'],
      language:{get:()=> 'auto'}
    })
    // Owned server: exact numeric localhost, one multipart request,
    // synthetic credential and response only. The real DeepSeek provider
    // implementation builds the body and parses its result.
    server=createServer(async(req,res)=>{
      try{
        posts++;assert.equal(posts,1)
        let size=0;const pieces=[]
        for await(const chunk of req){size+=chunk.length;assert.ok(size<=capacity*960+1024);pieces.push(chunk)}
        attachment(req,wave,Buffer.concat(pieces));validated++
        if(withdraw){ctrl.abort();res.destroy();return}
        const data=JSON.stringify({text:TRANSCRIPT,duration_ms:frames*30})
        res.writeHead(200,{'content-type':'application/json','content-length':Buffer.byteLength(data)})
        res.end(data)
      }catch{blocked++;res.writeHead(409);res.end()}
    })
    server.listen(0,'127.0.0.1');await once(server,'listening')
    port=server.address().port
    endpoint='http://127.0.0.1:'+port+'/v1/tools/asr'
    const billing=[];let normalCalls=0
    const auth={
      // Explicitly owned fake auth service. No actual credentials or profile;
      // the scoped case proves the real provider asks the original auth
      // service for only the fixed absolute API-key route, never account.
      routeKind(route){assert.equal(route,'deepseek-official');return 'api-key'},
      candidates(req){
        assert.equal(req.consumer,'speech-to-text-deepseek')
        if(loaderMode&&req.accepts?.length===2){
          assert.deepEqual(req.accepts,['account','api-key']);assert.deepEqual(req.destination,{path:'/v1/tools/asr'})
          if(req.billing==='account')return []
          return [{kind:'api-key',endpoint,configured:async()=>true,resolve:async()=>{normalCalls++;throw Error('normal provider not invoked')}}]
        }
        assert.deepEqual(req.accepts,scoped?['api-key']:['account','api-key'])
        assert.deepEqual(req.destination,scoped?{url:endpoint}:{path:'/v1/tools/asr'})
        assert.ok((scoped?['api-key']:['account','api-key']).includes(req.billing));billing.push(req.billing)
        if(req.billing==='account')return []
        return [{kind:'api-key',endpoint,configured:async()=>true,
          resolve:async(signal)=>{signal.throwIfAborted();return {kind:'api-key',
            endpoint:deniedMode?endpoint+'/wrong':endpoint,headers:{authorization:'Bearer offline-fixture-speech'}}}}]
      }
    }
    let result=null
    if(scoped){
      // Retain a normal official provider registration. The scoped helper
      // uses a distinct ID and must never touch this original selection.
      let normal,loader,id,services,installed
      if(loaderMode){
        assert.ok(installedCompanion)
        installed=await import(pathToFileURL(join(installedCompanion,'speech-provider.mjs')).href)
        class OwnedAuth extends Service {constructor(c){super(c,'deepseekAuth',true)} routeKind(...x){return auth.routeKind(...x)} candidates(...x){return auth.candidates(...x)}}
        new OwnedAuth(ctx)
        const {default:Loader}=await import(await verifiedModule(modules,'cordis-plugin-loader',officialVersion))
        await ctx.plugin(Loader,{baseUrl:pathToFileURL(join(modules,'owned-fixture.mjs')).href}).await()
        loader=ctx.get('loader');await assert.rejects(async()=>installed.loadOfficialSpeechServices(ctx))
        id=await loader.create({id:'speech-to-text-deepseek',name:'@deepseek-ai/dsh-speech-to-text-deepseek',config:{providerId:'deepseek-asr'}})
        await loader.await()
        normal=speech.resolve({providerId:'deepseek-asr',audio:wave,language:'auto'}).provider
        // Call from a true Cordis plugin context (as the original companion
        // does), not merely the root. Speech/loader are optional lookups.
        let companionCtx
        await ctx.plugin({inject:['deepseekAuth'],apply(c){companionCtx=c}}).await()
        assert.ok(companionCtx)
        services=installed.loadOfficialSpeechServices(companionCtx)
        assert.equal(services.providerApply,apply);assert.equal(services.providerCurrent(),true)
      }else{
        normal={info:{id:'deepseek-asr',name:'normal',location:'cloud',languages:['auto']},
          transcribe:async()=>{normalCalls++;throw Error('unrelated provider')}}
        const removeNormal=speech.register(normal);dispose.push(removeNormal)
      }
      try{
        if(!loaderMode){
          installed=installedCompanion===null?null:await import(pathToFileURL(join(installedCompanion,'speech-provider.mjs')).href)
          services=installed===null?{speechToText:speech,deepseekAuth:auth,providerApply:apply}:
            await installed.loadOfficialSpeechServices({get:key=>ctx.get(key),deepseekAuth:auth})
        }
        // A real PNPM virtual store may load a different module instance
        // from the original official Host service. Preflight pins its code;
        // only register on the existing service, never create another.
        if(installed!==null)assert.equal(typeof services.providerApply,'function')
        result=await (installed===null?transcribeOwnedSpeechFixture:installed.transcribeOwnedSpeechFixture)(services,
          {audio:wave,frames,signal:ctrl.signal,current:()=>!ctrl.signal.aborted},
          'http://127.0.0.1:'+port)
        settled=true
      }catch(e){
        if(!deniedMode&&(!withdraw||!ctrl.signal.aborted))throw e
      }
      assert.equal(normalCalls,0)
      assert.equal(speech.resolve({providerId:'deepseek-asr',audio:wave,language:'auto'}).provider,normal)
      assert.throws(()=>speech.resolve({providerId:'kouwen-approved-deepseek-asr',audio:wave,language:'auto'}))
      if(loaderMode){
        let disposed=false
        ctx.on('loader/partial-dispose',entry=>{
          if(entry===services.providerEntry||!services.providerCurrent())disposed=true
        },{global:true})
        loader.remove(id);await loader.await()
        assert.equal(disposed,true)
        assert.equal(services.providerCurrent(),false)
        assert.throws(()=>installed.loadOfficialSpeechServices(ctx))
      }
      assert.ok(billing.length>0&&billing.every(b=>b==='api-key'))
      if(!withdraw&&!deniedMode)assert.equal(result,TRANSCRIPT)
      else assert.equal(settled,false)
    }else{
      // Historical actual provider baseline with its ordinary account-first
      // selection; still only the owned fake credential and receiver.
      apply({speechToText:speech,deepseekAuth:auth,on(){},effect(factory){dispose.push(factory())}},
        {providerId:'deepseek-asr',timeoutMs:4000,maxRequestBytes:MAX_PCM+44,maxDurationSeconds:20,maxResponseBytes:65536})
      const spec=speech.resolve({providerId:'deepseek-asr',audio:wave,language:'auto'})
      assert.equal(spec.provider.info.id,'deepseek-asr')
      assert.equal(spec.audio,wave)
      try{result=await speech.transcribe(spec,ctrl.signal);settled=true}catch(e){if(!withdraw||!ctrl.signal.aborted)throw e}
      assert.ok(billing.includes('account')&&billing.includes('api-key'))
      if(!withdraw){
        assert.equal(result?.text,TRANSCRIPT);assert.equal(result.audioSeconds,frames*30/1000)
        assert.ok(Number.isFinite(result.inferenceSeconds)&&result.inferenceSeconds>=0)
      }else assert.equal(settled,false)
    }
    assert.equal(posts,deniedMode?0:1);assert.equal(validated,deniedMode?0:1)
    assert.equal(blocked,0);assert.equal(connections,deniedMode?0:1)
    return {actualOfficialService:true,actualOfficialProvider:true,actualArtifactCodeMatches:true,
      apiKeyFixtureOnly:true,scopedProvider:scoped,wrongRouteDenied:deniedMode,frames,roundedSeconds:Math.ceil(frames*.03),ownedPosts:posts,ownedConnections:connections,
      validated,blocked,returned:settled,withdrawn:ctrl.signal.aborted,
      transcript:settled?TRANSCRIPT:null,officialTaskSubmitted:0,realProvider:0,device:0,...(loaderMode?{actualLoadedOfficialRow:true,normalProviderUntouched:true,removedRowRejected:true}: {})}
  }finally{
    ctrl.abort()
    for(const finish of dispose.reverse())await finish?.()
    if(server){server.closeAllConnections?.();await new Promise(r=>server.close(r))}
    globalThis.fetch=originalFetch
    net.Socket.prototype.connect=originalConnect
    callerSignal?.removeEventListener('abort',externalAbort)
    dns.lookup=lookup;dns.promises.lookup=lookupAsync;dgram.createSocket=originalDgram
    for(const restore of restores.reverse())restore()
    syncBuiltinESMExports()
  }
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)try{
  const modules=process.argv[2],mode=process.argv[3]
  assert.ok(process.argv.length===4||process.argv.length===5)
  const result=await runOfficialSpeechFixture(modules,mode,null,null,null,false,process.argv[4]??'0.4.0-alpha.1')
  process.stdout.write(JSON.stringify(result)+'\n')
}catch{
  // Never expose service/secret content, paths, bytes or raw exceptions.
  process.stdout.write(JSON.stringify({officialSpeechFixtureFailed:true,realProvider:0,device:0})+'\n')
  process.exitCode=2
}
