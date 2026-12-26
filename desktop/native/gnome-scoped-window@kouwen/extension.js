import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Clutter from 'gi://Clutter';
import Meta from 'gi://Meta';
import Shell from 'gi://Shell';
import St from 'gi://St';
import * as Config from 'resource:///org/gnome/shell/misc/config.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import { Extension } from 'resource:///org/gnome/shell/extensions/extension.js';
import { ScopedWindow, captureActor } from './scoped.mjs';

const DEST='org.kouwen.ScopedWindow1';
const PATH='/org/kouwen/ScopedWindow1';
const IFACE=`<node><interface name="${DEST}">
<method name="GetVersion"><arg type="u" direction="out"/></method>
<method name="Request"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>
<method name="RequestPointerCheck"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>
<method name="RequestPointerMotion"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>
<method name="PointerLocal"><arg type="b" direction="out"/><arg type="u" direction="out"/><arg type="u" direction="out"/></method>
<method name="CheckPoint"><arg type="u" direction="in"/><arg type="u" direction="in"/><arg type="b" direction="out"/></method>
<method name="State"><arg type="s" direction="out"/><arg type="u" direction="out"/><arg type="u" direction="out"/><arg type="u" direction="out"/><arg type="u" direction="out"/><arg type="u" direction="out"/></method>
<method name="Capture"><arg type="s" direction="out"/><arg type="t" direction="out"/><arg type="t" direction="out"/><arg type="u" direction="out"/><arg type="u" direction="out"/><arg type="u" direction="out"/><arg type="u" direction="out"/><arg type="u" direction="out"/></method>
<method name="Stop"><arg type="b" direction="out"/></method>
</interface></node>`;

// No enumeration or arbitrary ID lookup. The exact real focus at the local
// selection is the only target, restricted to native Wayland and one monitor.
function sample() {
  if(Main.sessionMode.isLocked||Main.sessionMode.isGreeter||!Meta.is_wayland_compositor()
      ||global.display.get_n_monitors()!==1)return null;
  const window=global.display.focus_window;
  if(!window||window.minimized||window.get_client_type()!==Meta.WindowClientType.WAYLAND
      ||window.get_monitor()!==0)return null;
  const actor=window.get_compositor_private();
  if(!actor||!actor.visible||actor.meta_window!==window)return null;
  const r=window.get_frame_rect(), m=global.display.get_monitor_geometry(0);
  if(r.x<m.x||r.y<m.y||r.x+r.width>m.x+m.width||r.y+r.height>m.y+m.height)return null;
  return {window,actor,id:window.get_stable_sequence(),pid:window.get_pid(),display:1,
          x:r.x,y:r.y,width:r.width,height:r.height,scale:actor.get_resource_scale()};
}

// A one-shot local picking observation, not a pointer injector/target lock.
// The standard RemoteDesktop button will still be a seat-global event.
function selectedLocal(target) {
  const [px,py,modifiers]=global.get_pointer();
  if(modifiers!==0||!Number.isSafeInteger(px)||!Number.isSafeInteger(py))return null;
  if(px<target.x||py<target.y||px>=target.x+target.width||py>=target.y+target.height)return null;
  let actor=global.stage.get_actor_at_pos(Clutter.PickMode.ALL,px,py);
  for(let n=0;actor&&n<32;n++,actor=actor.get_parent())
    if(actor===target.actor)return [px-target.x,py-target.y];
  return null;
}
function selectedPoint(target,x,y) {
  const [px,py,modifiers]=global.get_pointer();
  if(modifiers!==0||Math.abs(px-(target.x+x))>6||Math.abs(py-(target.y+y))>6)return false;
  if(px<target.x||py<target.y||px>=target.x+target.width||py>=target.y+target.height)return false;
  let actor=global.stage.get_actor_at_pos(Clutter.PickMode.ALL,px,py);
  for(let n=0;actor&&n<32;n++,actor=actor.get_parent())if(actor===target.actor)return true;
  return false;
}

export default class KouWenScopedWindow extends Extension {
  enable() {
    const major=Number.parseInt(Config.PACKAGE_VERSION,10);
    if(major!==46||!Meta.is_wayland_compositor())throw Error('unsupported GNOME');
    if(this.scope?.busy)throw Error('previous capture still ending');
    Gio._promisify(Shell.Screenshot,'composite_to_stream');
    this.scope=new ScopedWindow(()=>GLib.get_monotonic_time(),sample);
    this.panel=new PanelMenu.Button(0.0,'叩问单窗口共享',false);
    this.icon=new St.Icon({icon_name:'screen-shared-symbolic',style_class:'system-status-icon'});
    this.panel.add_child(this.icon);
    this.hint=new PopupMenu.PopupMenuItem('无共享请求',{reactive:false});
    this.approve=new PopupMenu.PopupMenuItem('允许当前窗口');
    this.stopItem=new PopupMenu.PopupMenuItem('停止共享');
    this.approve.setSensitive(false);this.stopItem.setSensitive(false);
    this.panel.menu.addMenuItem(this.hint);this.panel.menu.addMenuItem(this.approve);
    this.panel.menu.addMenuItem(this.stopItem);
    this.panel.menu.connect('open-state-changed',(_menu,open)=>{
      if(open)this.selected=this.scope.selection();this._label();
    });
    this.approve.connect('activate',()=>{
      const selected=this.selected;
      if(this.scope.approve(selected)){
        try {this._bindWindow(selected.window);} catch {this.scope.retire();}
      }
      this.selected=null;this._label();
    });
    this.stopItem.connect('activate',()=>{this.scope.retire();this._label();});
    Main.panel.addToStatusArea('kouwen-scoped-window',this.panel);
    this.focusSignal=global.display.connect('notify::focus-window',()=>{
      this.scope.current();this._label();
    });
    this.modeSignal=Main.sessionMode.connect('updated',()=>{
      this.scope.current();this._label();
    });
    this.impl=Gio.DBusExportedObject.wrapJSObject(IFACE,this);
    this.impl.export(Gio.DBus.session,PATH);
    // Never replace an existing bus owner; client independently verifies the
    // same unique name as the actual system GNOME Shell process.
    this.name=Gio.bus_own_name_on_connection(Gio.DBus.session,DEST,Gio.BusNameOwnerFlags.NONE,
      null,()=>{this.scope?.retire();this._label();});
    this._label();
  }
  _label() {
    if(!this.panel)return;
    const r=this.scope.request;
    const pending=r?.phase==='pending', active=r?.phase==='active';
    if(!active)this._unbindWindow();
    this.hint.label.text=pending?`叩问${r.motion?'选窗内指针移动及点位核对（系统设备许可覆盖整桌面）':r.pointer?'自有窗口点位核对':'共享'}请求：${r.code}。核对本机提示后选择窗口。`:
      active?'正在共享一个窗口':this.scope.busy?'停止中，等待本次读取结束':'未共享';
    let title='当前窗口';
    try {title=this.selected?.window?.get_title()??title;} catch {}
    this.approve.label.text=pending&&this.selected?`允许：${title.slice(0,64)}`:'允许当前窗口';
    this.approve.setSensitive(pending&&Boolean(this.selected));
    this.stopItem.setSensitive(pending||active||this.scope.busy);
    this.panel.visible=Boolean(pending||active||this.scope.busy);
  }
  _bindWindow(window) {
    this._unbindWindow();
    this.windowOwner=window;this.windowSignals=[];
    for(const signal of ['unmanaged','size-changed','position-changed','workspace-changed','notify::minimized']){
      const id=window.connect(signal,()=>{
        if(this.windowOwner!==window)return;
        // Any actual observed target lifecycle/geometry transition retires
        // the selected lease; even return to identical geometry cannot revive.
        this.scope.retire();this._label();
      });
      this.windowSignals.push(id);
    }
  }
  _unbindWindow() {
    const window=this.windowOwner, ids=this.windowSignals??[];
    this.windowOwner=null;this.windowSignals=[];
    if(window)for(const id of ids){try {window.disconnect(id);}catch {}}
  }
  _watch(peer) {
    if(this.watch)Gio.bus_unwatch_name(this.watch);
    this.watch=Gio.bus_watch_name_on_connection(Gio.DBus.session,peer,
      Gio.BusNameWatcherFlags.NONE,null,()=>{this.scope?.lost(peer);this._label();});
    if(this.timer)GLib.source_remove(this.timer);
    this.timer=GLib.timeout_add(GLib.PRIORITY_DEFAULT,250,()=>{
      this.scope.current();this._label();
      if(this.scope.request?.phase==='retired'&&!this.scope.busy){this.timer=0;return GLib.SOURCE_REMOVE;}
      return GLib.SOURCE_CONTINUE;
    });
  }
  GetVersion(){return 3;}
  RequestAsync([code],invocation){this._request(code,invocation,false);}
  RequestPointerCheckAsync([code],invocation){this._request(code,invocation,true);}
  RequestPointerMotionAsync([code],invocation){this._request(code,invocation,true,true);}
  PointerLocalAsync(_,invocation){
    const row=this.scope.localPoint(invocation.get_sender(),selectedLocal);
    invocation.return_value(new GLib.Variant('(buu)',row));
  }
  _request(code,invocation,pointer,motion=false){
    const peer=invocation.get_sender();
    const accepted=this.scope.prepare(peer,code,pointer,motion);
    if(accepted){this.selected=null;this._watch(peer);this._label();}
    invocation.return_value(new GLib.Variant('(b)',[accepted]));
  }
  CheckPointAsync([x,y],invocation){
    const ok=this.scope.checkPoint(invocation.get_sender(),x,y,selectedPoint);
    invocation.return_value(new GLib.Variant('(b)',[ok]));
  }
  StateAsync(_,invocation){
    invocation.return_value(new GLib.Variant('(suuuuu)',this.scope.state(invocation.get_sender())));
  }
  async CaptureAsync(_,invocation){
    const scope=this.scope;
    try{
      const payload=await scope.capture(invocation.get_sender(),
        (target,live)=>captureActor({Gio,GLib,Shell},target,live));
      if(this.scope!==scope||!scope.current())throw Error('scope retired');
      invocation.return_value(new GLib.Variant('(sttuuuuu)',payload));
    }catch{
      invocation.return_dbus_error(DEST+'.Unavailable','Window capture unavailable');
    }finally{this._label();}
  }
  StopAsync(_,invocation){
    const known=this.scope.stop(invocation.get_sender());this._label();
    invocation.return_value(new GLib.Variant('(b)',[known]));
  }
  disable(){
    this.scope?.retire();this.selected=null;this._unbindWindow();
    if(this.timer)GLib.source_remove(this.timer);
    if(this.watch)Gio.bus_unwatch_name(this.watch);
    if(this.focusSignal)global.display.disconnect(this.focusSignal);
    if(this.modeSignal)Main.sessionMode.disconnect(this.modeSignal);
    if(this.impl)this.impl.unexport();
    if(this.name)Gio.bus_unown_name(this.name);
    this.panel?.destroy();
    this.timer=this.watch=this.focusSignal=this.modeSignal=this.name=0;
    this.impl=this.panel=null;
    // A pending async capture retains the retired scope, never current authority.
  }
}
