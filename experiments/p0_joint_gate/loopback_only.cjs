// Test-only, in the disposable SDK child. Never used by KouWen.
'use strict';
const net = require('node:net');
const fs = require('node:fs');
const origin = new URL(process.env.DEEPSEEK_BASE_URL);
if (origin.protocol !== 'http:' || origin.hostname !== '127.0.0.1' || !origin.port) throw Error('invalid fixture');
const expected = origin.port;
const before = net.Socket.prototype.connect;
net.Socket.prototype.connect = function (...args) {
  const opts = Array.isArray(args[0]) ? args[0][0] : args[0];
  const [host,port]=typeof opts==='object'&&opts!==null
    ? [opts.host,opts.port] : [args[1],opts];
  if (host !== '127.0.0.1' || String(port)!==expected) throw Error('non-fixture socket denied');
  return before.apply(this,args);
};
const fetch0=globalThis.fetch;
globalThis.fetch=function(resource,init){
  const u=new URL(typeof resource==='string'||resource instanceof URL ? resource : resource.url);
  if(u.origin!==origin.origin || u.username || u.password)throw Error('non-fixture fetch denied');
  return fetch0(resource,{...init,redirect:'error'});
};
fs.writeFileSync(process.env.XK_FIXTURE_GUARD_MARKER,'ready',{mode:0o600});
