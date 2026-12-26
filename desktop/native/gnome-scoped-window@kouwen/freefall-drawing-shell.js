/* Linux GNOME 46 native display adapter for the MIT Freefall drawing model.
 * Only non-reactive St actors. This module never captures, triggers input,
 * grants permission, changes focus, or draws a system-looking prompt. */
import St from 'gi://St';
import Clutter from 'gi://Clutter';
import GLib from 'gi://GLib';
import Cairo from 'cairo';
import Pango from 'gi://Pango';
import {DrawingStore,prepare,paintScene} from './freefall-drawing.mjs';
const now=()=>GLib.get_monotonic_time()/1e6;
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const rgb=c=>'rgba('+c.slice(0,3).map(x=>Math.round(x*255)).join(',')+','+c[3]+')';

function cairoSink(cr){
 const paint=(stroke,fill,width)=>{
  cr.setLineWidth(width);cr.setLineCap(Cairo.LineCap.ROUND);cr.setLineJoin(Cairo.LineJoin.ROUND);
  if(fill){cr.setSourceRGBA(...fill);if(stroke)cr.fillPreserve();else cr.fill();}
  if(stroke){cr.setSourceRGBA(...stroke);cr.stroke();}
 };
 return {count:0,
  path(points,stroke,fill,width,closed){
   if(points.length<2)return;this.count++;cr.newPath();cr.moveTo(...points[0]);
   for(const p of points.slice(1))cr.lineTo(...p);
   if(closed)cr.closePath();paint(stroke,fill,width);
  },
  circle(p,r,fill,stroke,width){this.count++;cr.newPath();cr.arc(p[0],p[1],r,0,2*Math.PI);paint(stroke,fill,width);}
 };
}

export class ShellDrawing {
 constructor({parent,modal,monitor,readState,onEmpty=()=>{}}){
  if(!parent||!modal||modal.get_parent()!==parent||!Array.isArray(monitor))throw Error('drawing layer unavailable');
  this.store=new DrawingStore();this.monitor=[...monitor];this.readState=readState;this.onEmpty=onEmpty;
  this.pending=null;this.labels=[];this.timer=0;this.closed=false;this.detached=false;this.nextCheck=0;
  try{
  this.actor=new St.Widget({reactive:false,can_focus:false,track_hover:false,layout_manager:new Clutter.FixedLayout()});
  this.actor.set_position(monitor[0],monitor[1]);this.actor.set_size(monitor[2],monitor[3]);
  this.actor.set_clip_to_allocation(true);
  this.area=new St.DrawingArea({reactive:false,can_focus:false,track_hover:false});
  this.area.set_position(0,0);this.area.set_size(monitor[2],monitor[3]);this.actor.add_child(this.area);
  // Existing Shell modal group remains above drawings. No raise/focus calls.
  parent.insert_child_below(this.actor,modal);
  this.repaint=this.area.connect('repaint',()=>this.paint());
  this.actor.hide();
  if(this.actor.get_parent()!==parent||this.actor.reactive||this.area.reactive)throw Error('drawing surface unavailable');
  }catch(err){try{this.actor?.destroy();}catch{}throw err;}
 }
 ready(){return !this.closed&&this.actor?.get_parent()!==null&&!this.actor.reactive&&!this.area.reactive;}
 _state(){try{let s=this.readState();return s?.phase==='active'&&eq(s.monitor,this.monitor)?s:null;}catch{return null;}}
 draw(spec,source,epoch,ttl,done){
  if(!this.ready()||this.detached||this.pending)return done(false);
  let s=this._state();
  if(!s||s.epoch!==epoch)return done(false);
  let item=prepare(spec,source,this.monitor,s.masks,now());
  if(!item)return done(false);
  if(ttl!==null&&item.shape!=='clear'&&item.shape!=='erase'){
   item.keep=false;item.legacy=true;item.duration=Math.min(item.duration,ttl/1000);item.until=item.start+ttl/1000;
  }
  if(!this.store.apply(item,now()))return done(false);
  if(!this.store.items.length){this.hide();return done(true);}
  this.pending={done,until:now()+.65,epoch};
  this.actor.show();this.area.queue_repaint();
  this._timer();
 }
 _timer(){
  if(this.timer)return;
  this.timer=GLib.timeout_add(GLib.PRIORITY_DEFAULT,33,()=>{
   if(this.closed){this.timer=0;return GLib.SOURCE_REMOVE;}
   const t=now();
   if(t>=this.nextCheck){
    this.nextCheck=t+.125;
    let s=this._state();if(!s){this.timer=0;this.clear(false);return GLib.SOURCE_REMOVE;}
    if(this.store.removeMasked(this.monitor,s.masks))this.area.queue_repaint();
   }
   if(this.pending&&t>=this.pending.until){this.timer=0;this.clear(false);return GLib.SOURCE_REMOVE;}
   if(this.store.expire(t))this.area.queue_repaint();
   if(!this.store.items.length){this.hide();this.timer=0;return GLib.SOURCE_REMOVE;}
   if(this.store.animating(t)||this.pending)this.area.queue_repaint();
   return GLib.SOURCE_CONTINUE;
  });
 }
 _label(i,desc){
  let label=this.labels[i];
  if(!label){label=new St.Label({reactive:false,can_focus:false,track_hover:false});
   label.clutter_text.set_line_wrap(true);label.clutter_text.set_ellipsize(Pango.EllipsizeMode.END);
   this.actor.add_child(label);this.labels.push(label);}
  let [x,y,w,h]=desc.r;let text=desc.text,style;
  if(desc.kind==='step'){style='color:white;font-weight:bold;font-size:13px;text-align:center;';}
  else if(desc.kind==='card'||desc.kind==='answer'){
   text='Freefall\n'+text;style='color:#fff;font-size:13px;background-color:rgba(24,27,32,0.94);border:1px solid '+rgb(desc.color)+';border-left:3px solid '+rgb(desc.color)+';border-radius:10px;padding:9px;';
  }else if(desc.kind==='text'){text='F  '+text;style='color:'+rgb(desc.color)+';font-size:15px;font-weight:bold;text-shadow:0 1px 3px rgba(0,0,0,0.9);';}
  else{text='F  '+text;style='color:white;font-size:12.5px;font-weight:bold;background-color:'+rgb(desc.color)+';border:1px solid rgba(255,255,255,0.85);border-radius:12px;padding:3px 8px;';}
  if(label.text!==text)label.set_text(text); // plain text, NEVER markup
  if(label.style!==style)label.set_style(style);
  label.set_position(x,y);label.set_size(w,h);label.opacity=Math.round(255*desc.alpha);label.show();
 }
 paint(){
  if(this.closed)return;
  const cr=this.area.get_context();let good=false;
  try{
   cr.setOperator(Cairo.Operator.CLEAR);cr.paint();cr.setOperator(Cairo.Operator.OVER);
   const sink=cairoSink(cr),labels=paintScene(sink,this.store,now());
   labels.forEach((r,i)=>this._label(i,r));
   for(let i=labels.length;i<this.labels.length;i++)this.labels[i].hide();
   good=(sink.count>0||labels.length>0)&&this.actor.mapped===true&&this.area.mapped===true&&this.actor.reactive===false;
  }catch{good=false;}finally{try{cr.$dispose();}catch{}}
  const p=this.pending;
  if(p&&good){
   const s=this._state();
   if(!s||s.epoch!==p.epoch||this.store.removeMasked(this.monitor,s.masks)){this.pending=null;this.clear(false);p.done(false);return;}
   this.pending=null;p.done(true); // Local compositor repaint, not human acknowledgement.
  }
 }
 hide(){this.actor?.hide();for(const l of this.labels)l.hide();this.onEmpty();}
 clear(ok=true){
  this.store.clear();this.hide();
  if(this.pending){const p=this.pending;this.pending=null;p.done(ok);}
  if(this.timer){GLib.source_remove(this.timer);this.timer=0;}
 }
 finish(keep){this.detached=true;if(!keep)this.clear(false);}
 destroy(){
  if(this.closed)return;
  this.clear(false);this.closed=true;
  try{this.area.disconnect(this.repaint);}catch{}
  this.actor.destroy();this.actor=this.area=null;this.labels=[];
 }
}
