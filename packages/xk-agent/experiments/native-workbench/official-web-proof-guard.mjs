// Preload ONLY in the isolated official Web proof. Retains the old exact
// model receiver TCP/fetch guard, and denies secondary process/UDP/DNS
// routes before the full official profile loads. Not an OS sandbox.
import '../native-team/loopback-guard.mjs'
import child from 'node:child_process'
import dns from 'node:dns'
import dgram from 'node:dgram'
import {syncBuiltinESMExports} from 'node:module'

if(process.env.XK_OFFICIAL_WEB_PROOF!=='1'||
   process.env.DEEPSEEK_API_KEY!=='offline-fixture')throw Error('Official Web synthetic guard required')
const deny=()=>{throw Error('Synthetic Web secondary effect denied')}
for(const name of ['spawn','spawnSync','exec','execSync','execFile','execFileSync','fork'])
  child[name]=deny
dgram.createSocket=deny
const numeric=(host)=>{if(host!=='127.0.0.1')deny()}
const lookup=dns.lookup
dns.lookup=function(host,...args){numeric(host);return lookup.call(dns,host,...args)}
const lookupAsync=dns.promises.lookup
dns.promises.lookup=function(host,...args){numeric(host);return lookupAsync.call(this,host,...args)}
for(const name of Object.keys(dns).filter(x=>x==='reverse'||x==='lookupService'||x.startsWith('resolve')))
  if(typeof dns[name]==='function')dns[name]=deny
for(const name of Object.keys(dns.promises).filter(x=>x==='reverse'||x==='lookupService'||x.startsWith('resolve')))
  if(typeof dns.promises[name]==='function')dns.promises[name]=deny
syncBuiltinESMExports()
