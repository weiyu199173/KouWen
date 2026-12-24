// This distinct Node profile admits only exact private HTTP endpoints.
// Application-layer defense in depth, not an OS sandbox.
import net from 'node:net'
const model=Number(process.env.XK_PUBLIC_MODEL_PORT),search=Number(process.env.XK_PUBLIC_SEARCH_PORT)
const port=p=>Number.isInteger(p)&&p>0&&p<65536
const token=process.env.DEEPSEEK_API_KEY
if(!port(model)||!port(search)||typeof token!=='string'||!/^kw-search-[A-Za-z0-9_-]{40,64}$/.test(token)||
   process.env.DEEPSEEK_BASE_URL!==`http://127.0.0.1:${model}`)throw Error('public-search private relay missing')
const modelUrl=`http://127.0.0.1:${model}/v1/messages`
const searchUrl=`http://127.0.0.1:${search}/v1/tools/search`
const allowed=new Set([modelUrl,searchUrl])
let modelAttempts=0,searchAttempts=0
const originalFetch=globalThis.fetch
globalThis.fetch=function(input,init){
  const url=typeof input==='string'||input instanceof URL?String(input):input?.url
  if(!allowed.has(url)||init?.method!=='POST'||init?.redirect!=='error'||
     (url===modelUrl?modelAttempts>=2:searchAttempts>=1))
    return Promise.reject(Error('QA blocked out-of-scope or over-budget request'))
  if(url===modelUrl)modelAttempts++;else searchAttempts++
  return originalFetch.call(globalThis,input,init)
}
const originalConnect=net.Socket.prototype.connect
net.Socket.prototype.connect=function(...args){
  const o=Array.isArray(args[0])?args[0][0]:args[0]
  if(typeof o!=='object'||o===null||o.host!=='127.0.0.1'||
     ![model,search].includes(Number(o.port))||o.path!==undefined)throw Error('QA blocked non-relay socket')
  return originalConnect.apply(this,args)
}
