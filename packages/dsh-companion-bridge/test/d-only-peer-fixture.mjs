// Software-only private Unix pairing fixture. No actual official app,
// profile, provider, credential or external network.
import assert from 'node:assert/strict'
import {createHash,createHmac,randomBytes} from 'node:crypto'
import {createServer} from 'node:net'
import {once} from 'node:events'
import {mkdtemp,mkdir,chmod,writeFile,unlink,rm,stat} from 'node:fs/promises'
import {join} from 'node:path'
import {apply} from '../index.mjs'
import {ownerReply,signOwnerGrant} from '../native-owner-bridge.mjs'
export const sha=v=>createHash('sha256').update(v).digest('hex')
const random=n=>randomBytes(n).toString('hex')
const delay=ms=>new Promise(r=>setTimeout(r,ms))

export async function pair(services,{scopeSha256=null,flags={},config={}}={}){
  const temp=await mkdtemp('/tmp/kd-'),id=random(16),secret=random(32)
  const root=join(temp,'kouwen-dsh-'+id)
  await mkdir(root,{mode:0o700})
  const changes={XDG_RUNTIME_DIR:temp,XDG_DATA_HOME:temp,DSH_KOUWEN_PAIR_ID:id,DSH_KOUWEN_PAIR_SECRET:secret,
    DSH_KOUWEN_NATIVE_D_ONLY:'1',DSH_KOUWEN_D_SCOPE_SHA256:scopeSha256??undefined,
    DSH_KOUWEN_VOICE_PREVIEW:undefined,DSH_KOUWEN_LISTENING_PREVIEW:undefined,
    DSH_KOUWEN_NATIVE_LISTENING:undefined,DSH_KOUWEN_DIRECT_FIRST:undefined,...flags}
  const old=Object.fromEntries(Object.keys(changes).map(k=>[k,process.env[k]]))
  for(const [k,v] of Object.entries(changes))if(v===undefined)delete process.env[k];else process.env[k]=v
  const calls=[],events=[],disposers=[],ctx={
    get(k){calls.push(k);return services(k)},
    appReady:{onReady(fn){fn();return ()=>{}}},
    on(event,fn,opts){events.push(event);assert.equal(opts.global,true)},
    effect(fn){disposers.push(fn())},
    get deepseekLlmApiExtensions(){assert.fail('D-only must not install legacy wire fence')},
    get deepseekAuth(){assert.fail('D-only must only use public ctx.get binding')}
  }
  const mac=parts=>createHmac('sha256',Buffer.from(secret,'hex')).update(JSON.stringify(parts)).digest('hex')
  try{apply(ctx,config)}
  finally{
    for(const [k,v] of Object.entries(old))if(v===undefined)delete process.env[k];else process.env[k]=v
  }
  async function exchange(op,payload,{requestId=random(16),reject=false,corruptGrant=false,corruptPayload=false}={}){
    let connections=0,socket=null,timer=null
    const path=join(root,'bridge.sock'),grantPath=join(root,'grant.json')
    const g={kind:'owner-v3',nonce:random(32),expiresAtMs:Date.now()+10000,requestId,op,
      payloadHash:sha(JSON.stringify(payload))}
    const unsigned={...g,mac:signOwnerGrant(secret,g)}
    if(corruptGrant)unsigned.mac='0'.repeat(64)
    const server=createServer()
    const response=new Promise((resolve,rejectPromise)=>server.on('connection',s=>{
      connections++;socket=s;let buf='',ready=null
      s.on('error',rejectPromise)
      s.on('data',b=>{
        try{
          buf+=b.toString('utf8');let i
          while((i=buf.indexOf('\n'))>=0){
            const row=JSON.parse(buf.slice(0,i));buf=buf.slice(i+1)
            if(ready===null){
              assert.equal(row.kind,'owner-ready')
              assert.equal(row.protocol,'kouwen-native-owner-d-only-v1')
              assert.equal(row.scopeSha256,scopeSha256)
              assert.equal(row.nonce,g.nonce);assert.equal(row.requestId,g.requestId);assert.equal(row.op,g.op)
              assert.equal(row.proof,mac(['kouwen-d-only-ready-v1',g.nonce,g.requestId,g.op,g.payloadHash,scopeSha256]))
              ready=row
              s.write(JSON.stringify({payload,proof:corruptPayload?'0'.repeat(64):
                mac(['kouwen-owner-admit-v3',g.nonce,g.requestId,g.op,g.payloadHash])})+'\n')
            }else{
              assert.deepEqual(row,ownerReply(secret,g,1,row.kind,row.data))
              resolve(row)
            }
          }
        }catch(e){rejectPromise(e)}
      })
    }))
    // Rejection test may deliberately leave this pending; never unhandled.
    response.catch(()=>{})
    try{
      server.listen(path);await once(server,'listening');await chmod(path,0o600)
      await writeFile(grantPath,JSON.stringify(unsigned),{mode:0o600,flag:'wx'})
      if(reject){
        await delay(650)
        assert.equal(connections,0,'must reject before ready/payload')
        await assert.rejects(stat(join(root,'used-'+g.nonce)),{code:'ENOENT'})
        return null
      }
      const result=await Promise.race([response,new Promise((_,j)=>{timer=setTimeout(()=>j(Error('synthetic local peer deadline')),4000)})])
      assert.equal(connections,1)
      assert.ok((await stat(join(root,'used-'+g.nonce))).isFile())
      return result
    }finally{
      if(timer!==null)clearTimeout(timer)
      socket?.destroy()
      await new Promise(r=>server.close(r))
      await unlink(grantPath).catch(()=>{})
      // A consumed old grant/socket can never become a different txn.
      // Give the original lane a turn to finish exact cleanup.
      await delay(15)
    }
  }
  return {root,calls,events,exchange,async close(){
    for(const d of disposers.reverse())d?.()
    await rm(temp,{recursive:true,force:true})
  }}
}
