// Weather QA only, JS defense in depth, not an OS sandbox.
import net from 'node:net'
const model=Number(process.env.XK_WEATHER_MODEL_PORT),weather=Number(process.env.XK_WEATHER_PORT)
const port=p=>Number.isInteger(p)&&p>0&&p<65536
if(!port(model)||!port(weather)||model===weather||process.env.DEEPSEEK_API_KEY!=='offline-fixture'||
   process.env.DEEPSEEK_BASE_URL!==`http://127.0.0.1:${model}`)throw Error('weather fixture configuration missing')
const allowed=new Set([`http://127.0.0.1:${model}/v1/messages`,`http://127.0.0.1:${weather}/weather`])
const originalFetch=globalThis.fetch
globalThis.fetch=function(input,init){
  const url=typeof input==='string'||input instanceof URL?String(input):input?.url
  if(!allowed.has(url)||init?.method!=='POST'||init?.redirect!=='error')
    return Promise.reject(Error('QA blocked non-fixture fetch'))
  return originalFetch.call(globalThis,input,init)
}
const originalConnect=net.Socket.prototype.connect
net.Socket.prototype.connect=function(...args){
  const o=Array.isArray(args[0])?args[0][0]:args[0]
  if(typeof o!=='object'||o===null||o.host!=='127.0.0.1'||
     ![model,weather].includes(Number(o.port))||o.path!==undefined)throw Error('QA blocked non-fixture socket')
  return originalConnect.apply(this,args)
}
