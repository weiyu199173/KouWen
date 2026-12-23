// QA worker only. Restrict this Node runtime's fetch and ordinary TCP to the
// synthetic endpoint; not an OS/network sandbox. Never used by product.
import net from 'node:net'
const port=Number(process.env.XK_TEAM_TEST_PORT)
if(!Number.isInteger(port)||port<1||port>65535||process.env.DEEPSEEK_API_KEY!=='offline-fixture'||
   process.env.DEEPSEEK_BASE_URL!==`http://127.0.0.1:${port}`) throw Error('fixture configuration missing')
const allowed=`http://127.0.0.1:${port}/v1/messages`
const originalFetch=globalThis.fetch
globalThis.fetch=function(input,init){
  const url=typeof input==='string'||input instanceof URL?String(input):input?.url
  if(url!==allowed||init?.method!=='POST'||init?.redirect!=='error')
    return Promise.reject(Error('QA blocked non-fixture fetch'))
  return originalFetch.call(globalThis,input,init)
}
const originalConnect=net.Socket.prototype.connect
net.Socket.prototype.connect=function(...args){
  const normalized=Array.isArray(args[0])?args[0][0]:args[0]
  if(typeof normalized!=='object'||normalized===null||normalized.host!=='127.0.0.1'||
    Number(normalized.port)!==port||normalized.path!==undefined)
    throw Error('QA blocked non-fixture socket')
  return originalConnect.apply(this,args)
}
