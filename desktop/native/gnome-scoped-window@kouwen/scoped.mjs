// Capture method adapted from Cua AI, Inc. MIT (2025), LICENSE.md
// trycua/cua@18e31c4ac9b7a61ddeedf1d3efe565252be130b8
// libs/cua-driver/wayland-helper/winrects@cua/extension.js L904–956.
// Preserve CUA-LICENSE.txt. No full stage, background clone, activation,
// cursor or input from the upstream helper. The caller must be approved in
// the actual Shell menu before the held actor can ever be sampled.
const LIMIT=3*1024*1024;
const seconds=45;
const same=(a,b)=>a&&b&&['window','actor','id','pid','display','x','y','width','height','scale']
  .every(k=>a[k]===b[k]);
const senderName=s=>typeof s==='string'&&/^:[0-9]+\.[0-9]+$/.test(s);
function valid(t) {
  return t&&t.window&&t.actor&&['id','pid','display','x','y','width','height'].every(k=>Number.isSafeInteger(t[k]))
    &&t.id>1&&t.id<=0xffffffff&&t.pid>0&&t.pid<0x80000000&&t.display===1
    &&t.width>0&&t.height>0&&t.width*t.height<=16_000_000
    &&Number.isFinite(t.scale)&&t.scale>0&&t.scale<=4;
}
const metadata=t=>[t.id,t.pid,t.display,t.width,t.height];
export class ScopedWindow {
  constructor(clock,sample) { this.clock=clock;this.sample=sample;this.request=null;this.target=null;this.busy=false; }
  _observe() {
    try { const t=this.sample(); return valid(t)?t:null; } catch { return null; }
  }
  _expire() {
    if(this.request&&this.clock()>=this.request.until) this.retire();
  }
  prepare(peer,code,pointer=false,motion=false) {
    this._expire();
    if(this.busy||this.request&&this.request.phase!=='retired'
       ||!senderName(peer)||typeof pointer!=='boolean'||typeof motion!=='boolean'||motion&&!pointer||typeof code!=='string'||!/^[0-9A-F]{6}$/.test(code)) return false;
    this.request={peer,code,phase:'pending',pointer,motion,until:this.clock()+seconds*1_000_000,captures:0,lastStart:0};
    this.target=null;return true;
  }
  selection() {
    this._expire(); return this.request?.phase==='pending'?this._observe():null;
  }
  // Only called from the local Shell menu activation, never from DBus.
  approve(selected) {
    this._expire();
    if(this.request?.phase!=='pending'||!valid(selected)||!same(selected,this._observe()))return false;
    this.target=Object.freeze({...selected});this.request.phase='active';return true;
  }
  current() {
    this._expire();
    if(this.request?.phase!=='active')return false;
    if(!same(this.target,this._observe())){this.retire();return false;}
    return true;
  }
  retire() {
    if(this.request)this.request.phase='retired';
    this.target=null;
    // Do NOT reset busy while an old texture encode is outstanding.
  }
  lost(peer) { if(this.request?.peer===peer)this.retire(); }
  state(peer) {
    this.current();
    if(this.request?.peer!==peer)return ['unavailable',0,0,0,0,0];
    if(this.request.phase==='active')return ['active',...metadata(this.target)];
    return [this.request.phase,0,0,0,0,0];
  }
  stop(peer) {
    if(this.request?.peer!==peer)return false;
    this.retire();return !this.busy;
  }
  checkPoint(peer,x,y,probe) {
    if(this.request?.peer!==peer||this.request.pointer!==true||!this.current()
       ||!Number.isInteger(x)||!Number.isInteger(y)||x<0||y<0
       ||x>=this.target.width||y>=this.target.height)return false;
    try {return probe(this.target,x,y)===true&&this.current();}
    catch {this.retire();return false;}
  }
  localPoint(peer,probe) {
    if(this.request?.peer!==peer||this.request.motion!==true||!this.current())return [false,0,0];
    try {
      const point=probe(this.target);
      if(!Array.isArray(point)||point.length!==2||!point.every(Number.isSafeInteger)
         ||point[0]<0||point[1]<0||point[0]>=this.target.width||point[1]>=this.target.height
         ||!this.current())return [false,0,0];
      return [true,...point];
    } catch {this.retire();return [false,0,0];}
  }
  async capture(peer,acquire) {
    if(this.request?.peer!==peer||this.busy||!this.current())throw Error('scope unavailable');
    const t=this.target, req=this.request, now=this.clock();
    if(req.captures>=8||req.lastStart&&now-req.lastStart<100_000)throw Error('capture limit');
    req.captures++;req.lastStart=now;this.busy=true;
    const live=()=>this.request===req&&this.target===t&&this.current();
    try {
      const result=await acquire(t,live);
      if(!live())throw Error('scope retired');
      return [...result,...metadata(t)];
    } catch(e) { this.retire();throw e; }
    finally { this.busy=false; }
  }
}

// Genuine GNOME Shell actor painting and memory PNG, original upstream
// frame/buffer/scale crop formulas. This captures exactly one actor, never
// global.stage. No clone is needed/retained: this candidate is foreground-only.
export async function captureActor({Gio,GLib,Shell},target,live) {
  let stream;
  try {
    if(!live())throw Error('scope retired');
    const {window,actor,scale}=target;
    const frame=window.get_frame_rect(), buffer=window.get_buffer_rect();
    const x=Math.round((frame.x-buffer.x)*scale),y=Math.round((frame.y-buffer.y)*scale);
    const width=Math.round(frame.width*scale),height=Math.round(frame.height*scale);
    if(frame.x!==target.x||frame.y!==target.y||frame.width!==target.width||frame.height!==target.height
       ||x<0||y<0||width<=0||height<=0||width>4096||height>4096||width*height>16_000_000)
      throw Error('invalid frame');
    const started=GLib.get_monotonic_time();
    const content=actor.paint_to_content(null);
    const texture=content?.get_texture();
    if(!texture||x+width>texture.get_width()||y+height>texture.get_height()||!live())
      throw Error('window content is unavailable');
    stream=Gio.MemoryOutputStream.new_resizable();
    await Shell.Screenshot.composite_to_stream(texture,x,y,width,height,1,null,0,0,1,stream);
    stream.close(null);
    if(!live()||stream.get_data_size()<=0||stream.get_data_size()>LIMIT)throw Error('capture retired or too large');
    const ended=GLib.get_monotonic_time();
    if(!Number.isSafeInteger(started)||!Number.isSafeInteger(ended)||started<=0||ended<started)
      throw Error('source clock invalid');
    const encoded=GLib.base64_encode(stream.steal_as_bytes().get_data());
    if(!live())throw Error('scope retired');
    return [encoded,started,ended];
  } finally {
    if(stream&&!stream.is_closed())stream.close(null);
  }
}
