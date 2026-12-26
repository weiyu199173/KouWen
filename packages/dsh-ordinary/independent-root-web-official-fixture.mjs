// Actual fixed published alpha.2 WebRuntime and Cordis, no external network.
// The provider is an explicitly fictional local substitute.
import assert from 'node:assert/strict'
import {createRequire,syncBuiltinESMExports} from 'node:module'
import {pathToFileURL} from 'node:url'
import {join} from 'node:path'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {createIndependentRootWeb} from './independent-root-web.mjs'
const [fixture]=process.argv.slice(2),req=createRequire(join(fixture,'package.json'))
const sha=p=>createHash('sha256').update(readFileSync(join(fixture,'node_modules',p))).digest('hex')
assert.equal(sha('@deepseek-ai/dsh-web/lib/index.js'),'3baf15a50bb0af333b2868ff7207ac9b271efaa42ed8f6ec9a2bbdf87d574200')
assert.equal(sha('@deepseek-ai/cordis/lib/index.js'),'5941791d9e44c93c53f8a41c69401cf9fe34298dbec47cf0e4144df944f99853')
let external=0
const deny=()=>{external++;throw Error('fixture denies external operations')}
const net=req('node:net'),dns=req('node:dns'),tls=req('node:tls'),dgram=req('node:dgram')
net.Socket.prototype.connect=deny;net.createConnection=deny;net.connect=deny;tls.connect=deny;dgram.createSocket=deny
for(const k of Object.keys(dns))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns[k]==='function')dns[k]=deny
for(const k of Object.keys(dns.promises))if((k==='lookup'||k==='lookupService'||k.startsWith('resolve')||k==='reverse')&&typeof dns.promises[k]==='function')dns.promises[k]=deny
globalThis.fetch=deny;syncBuiltinESMExports()
const load=async n=>import(pathToFileURL(req.resolve(n)))
const {Context}=await load('@deepseek-ai/cordis'),{WebRuntime}=await load('@deepseek-ai/dsh-web')
const ctx=new Context();await ctx.plugin(WebRuntime)
const route={provider:'deepseek-official',model:'fictional-configured',reasoningEffort:'high'},other={provider:'other-route',model:'fictional-other',reasoningEffort:null}
let selected=route,calls=[],ready=true,still=true
ctx.provide('agentDefaultModel',{currentSelection:()=>selected})
for(const id of ['deepseek-official','deepseek-search-api']){
 ctx.web.registerSearchProvider({id,available:()=>true,ready:async p=>{assert.equal(p,selected.provider);return ready},
   async search(r,signal){assert.equal(signal.aborted,false);calls.push({id,r});return {content:'虚构官方检索摘要',
     sources:Array.from({length:12},(_,i)=>({url:'https://example.org/'+i,title:'虚构来源'+i,summary:'虚构来源摘要'})),truncated:false}}})
}
const owner={},a=createIndependentRootWeb(ctx,{owner,verifyCurrentQuery:()=>still,current:()=>still})
assert.equal(a.available(),true)
const q1={requestId:'1'.repeat(24),query:'fictional current public query'},r1=await a.run(owner,q1,route,new AbortController().signal)
assert.equal(r1.status,'completed');assert.equal(r1.sources.length,10);assert.equal(r1.truncated,true);assert.equal(calls[0].id,'deepseek-official')
selected=other
const r2=await a.run(owner,{requestId:'2'.repeat(24),query:'fictional explicit different route'},other,new AbortController().signal)
assert.equal(r2.status,'completed');assert.equal(calls[1].id,'deepseek-search-api')
ready=false;assert.equal((await a.run(owner,{requestId:'3'.repeat(24),query:'unready'},other,new AbortController().signal)).status,'not_admitted')
ready=true;still=false;assert.equal((await a.run(owner,{requestId:'4'.repeat(24),query:'retired'},other,new AbortController().signal)).status,'not_admitted')
assert.equal(calls.length,2);assert.equal(external,0);a.close();await ctx.dispose?.()
console.log(JSON.stringify({actualOfficialWebRuntime:true,actualCordis:true,actualConfiguredRouteSelection:true,actualSourceCap:10,syntheticSearchCalls:2,credentialAndCurrentDenied:true,noSession:true,external:0}))
