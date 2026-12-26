/* Only a presentation lease. Not a Portal grant, desktop policy, input owner,
 * app-launch authority, or permission to capture. Credentials are supplied by
 * the trusted Shell's live unique bus sender and systemd user manager. */
export const APP_ID='io.github.weiyu199173.KouWen';
const TOKEN=/^[0-9a-f]{32}$/;
const PEER=/^:[0-9]+\.[0-9]+$/;
const UNIT=/^app-(?:gnome-)?io\.github\.weiyu199173\.KouWen-[A-Za-z0-9]+\.scope$/;
const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const size=s=>Array.isArray(s)&&s.length===2&&s.every(v=>Number.isSafeInteger(v)&&v>0)&&s[0]*s[1]<=16000000;
const rect=r=>Array.isArray(r)&&r.length===4&&r.every(Number.isSafeInteger)&&r[2]>0&&r[3]>0;
export function actualAppPeer(identity,peer){
 return Boolean(identity&&typeof peer==='string'&&PEER.test(peer)&&identity.peer===peer&&
  Number.isSafeInteger(identity.pid)&&identity.pid>1&&Number.isSafeInteger(identity.uid)&&identity.uid>=0&&
  identity.uid===identity.shellUid&&identity.appId===APP_ID&&typeof identity.unit==='string'&&UNIT.test(identity.unit)&&
  typeof identity.unitPath==='string'&&/^\/org\/freedesktop\/systemd1\/unit\/[A-Za-z0-9_]+$/.test(identity.unitPath)&&
  typeof identity.managerPeer==='string'&&PEER.test(identity.managerPeer));
}
export class PortalDrawingOwner {
 constructor({identify,monitors,allowed}){
  if(![identify,monitors,allowed].every(x=>typeof x==='function'))throw Error('actual Shell witnesses required');
  this.identify=identify;this.monitors=monitors;this.allowed=allowed;this.lease=null;this.seq=0;
 }
 _environment(geometry){try{return this.allowed()===true&&rect(geometry)&&this.monitors().filter(r=>rect(r)&&equal(r,geometry)).length===1;}catch{return false;}}
 begin(peer,token,geometry,source){
  if(this.lease||typeof token!=='string'||!TOKEN.test(token)||!size(source)||!this._environment(geometry))return null;
  let identity;try{identity=this.identify(peer);}catch{return null;}
  if(!actualAppPeer(identity,peer)||!this._environment(geometry))return null;
  const lease=Object.freeze({peer,token,identity:Object.freeze({...identity}),monitor:Object.freeze([...geometry]),source:Object.freeze([...source]),epoch:++this.seq});
  this.lease=lease;return lease;
 }
 state(lease){
  if(lease!==this.lease||!lease||!this._environment(lease.monitor))return null;
  // A renderer state only, NOT DesktopMaskScope's approval or metadata.
  // The selected original full-screen mode has no window masks.
  return {phase:'active',kind:'app-drawing-only',monitor:[...lease.monitor],epoch:lease.epoch,masks:[]};
 }
 current(lease,peer,token){
  if(!this.state(lease)||lease.peer!==peer||lease.token!==token)return false;
  try{const now=this.identify(peer);return Boolean(this.state(lease)&&actualAppPeer(now,peer)&&equal(now,lease.identity));}catch{return false;}
 }
 retire(lease){if(lease!==this.lease)return false;this.lease=null;return true;}
}
