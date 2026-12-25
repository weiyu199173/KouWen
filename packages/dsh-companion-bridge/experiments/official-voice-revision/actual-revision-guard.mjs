// Isolated fixture preload guard; not an OS sandbox, never production.
import net from 'node:net'
import dns from 'node:dns'
import dgram from 'node:dgram'
import child from 'node:child_process'
import {syncBuiltinESMExports} from 'node:module'
let port=null,blocked=0
export function allowOwnedPort(p){
 if(!Number.isInteger(p)||p<1||p>65535)throw Error('invalid owned port')
 port=p
}
export function blockCount(){return blocked}
const deny=()=>{blocked++;throw Error('non-owned fixture I/O denied')}
const originalConnect=net.Socket.prototype.connect
net.Socket.prototype.connect=function(...args){
 const o=Array.isArray(args[0])?args[0][0]:args[0]
 if(!o||typeof o!=='object'||o.host!=='127.0.0.1'||Number(o.port)!==port||(o.path!==undefined&&o.path!==null)||(o.hostname!==undefined&&o.hostname!=='127.0.0.1'))deny()
 return originalConnect.apply(this,args)
}
globalThis.fetch=deny // this fixture uses only node:http on its exact receiver
for(const name of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])child[name]=deny
dgram.createSocket=deny
const lookup=dns.lookup;dns.lookup=function(host,...a){if(host!=='127.0.0.1')deny();return lookup.call(this,host,...a)}
const lookupAsync=dns.promises.lookup;dns.promises.lookup=function(host,...a){if(host!=='127.0.0.1')deny();return lookupAsync.call(this,host,...a)}
for(const k of ['reverse','lookupService',...Object.keys(dns).filter(n=>n.startsWith('resolve'))]){
 if(typeof dns[k]==='function')dns[k]=deny
 if(typeof dns.promises[k]==='function')dns.promises[k]=deny
}
syncBuiltinESMExports()
