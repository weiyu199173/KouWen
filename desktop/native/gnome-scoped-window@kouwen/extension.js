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
import * as ModalDialog from 'resource:///org/gnome/shell/ui/modalDialog.js';
import * as Dialog from 'resource:///org/gnome/shell/ui/dialog.js';
import { Extension } from 'resource:///org/gnome/shell/extensions/extension.js';
import { ScopedWindow, captureActor } from './scoped.mjs';
import { ShellDrawing } from './freefall-drawing-shell.js';
import { PortalDrawingOwner, APP_ID } from './portal-drawing-owner.mjs';
import { DesktopMaskScope, validDesktopConsent, desktopConsentText, protectedWindow, protectedRegisteredApp } from './desktop-policy.mjs';

const DEST='org.kouwen.ScopedWindow1';
const PATH='/org/kouwen/ScopedWindow1';
const IFACE=`<node><interface name="${DEST}">
<method name="GetVersion"><arg type="u" direction="out"/></method>
<method name="GetDesktopPolicyVersion"><arg type="u" direction="out"/></method>
<method name="GetPortalDrawingVersion"><arg type="u" direction="out"/></method>
<method name="PortalDrawBegin"><arg type="s" direction="in"/><arg type="ai" direction="in"/><arg type="au" direction="in"/><arg type="b" direction="out"/><arg type="t" direction="out"/></method>
<method name="PortalDrawSubmit"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>
<method name="PortalDrawFinish"><arg type="s" direction="in"/><arg type="b" direction="in"/><arg type="b" direction="out"/></method>
<method name="GetDrawingVersion"><arg type="u" direction="out"/></method>
<method name="DesktopDrawBegin"><arg type="s" direction="in"/><arg type="t" direction="in"/><arg type="b" direction="out"/></method>
<method name="DesktopDrawSubmit"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>
<method name="DesktopDrawFinish"><arg type="s" direction="in"/><arg type="b" direction="in"/><arg type="b" direction="out"/></method>
<signal name="DesktopDrawCleared"><arg type="s"/><arg type="as"/></signal>
<method name="RequestDesktopPolicy"><arg type="s" direction="in"/><arg type="as" direction="in"/><arg type="b" direction="out"/></method>
<method name="RequestDesktopPolicyV2"><arg type="s" direction="in"/><arg type="as" direction="in"/><arg type="s" direction="in"/><arg type="b" direction="in"/><arg type="b" direction="out"/></method>
<method name="DesktopPolicyState"><arg type="s" direction="out"/></method>
<method name="DesktopPolicyAppState"><arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="b" direction="in"/><arg type="s" direction="out"/></method>
<method name="DesktopPolicyApplyApp"><arg type="s" direction="in"/><arg type="t" direction="in"/><arg type="s" direction="out"/></method>
<method name="StopDesktopPolicy"><arg type="b" direction="out"/></method>
<signal name="DesktopPolicyRevoked"/>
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
    this.desktopConsent=null;this.drawing=null;this.portalDrawing=null;
    this.portalDrawingOwner=new PortalDrawingOwner({identify:peer=>this._portalDrawIdentity(peer),
      monitors:()=>Array.from({length:global.display.get_n_monitors()},(_,i)=>{const m=global.display.get_monitor_geometry(i);return [m.x,m.y,m.width,m.height];}),
      allowed:()=>Meta.is_wayland_compositor()&&!Main.sessionMode.isLocked&&!Main.sessionMode.isGreeter});
    this.portalDrawMonitorSignal=Main.layoutManager.connect('monitors-changed',()=>this._dropPortalDrawing());
    this.scope=new ScopedWindow(()=>GLib.get_monotonic_time(),sample);
    this.desktop=new DesktopMaskScope(()=>GLib.get_monotonic_time(),()=>this._desktopSample(),()=>{
      this.desktopAppPending=null;this._dropDrawing();
      try{this.impl?.emit_signal('DesktopPolicyRevoked',new GLib.Variant('()',[]));}catch{}
      this._closeDesktopConsent();this._label();
    });
    this.desktopSignals=[];this.desktopWindows=new Map();
    this.panel=new PanelMenu.Button(0.0,'叩问单窗口共享',false);
    this.icon=new St.Icon({icon_name:'screen-shared-symbolic',style_class:'system-status-icon'});
    this.panel.add_child(this.icon);
    this.hint=new PopupMenu.PopupMenuItem('无共享请求',{reactive:false});
    this.approve=new PopupMenu.PopupMenuItem('允许当前窗口');
    this.stopItem=new PopupMenu.PopupMenuItem('停止共享');
    this.approve.setSensitive(false);this.stopItem.setSensitive(false);
    this.panel.menu.addMenuItem(this.hint);this.panel.menu.addMenuItem(this.approve);
    this.panel.menu.addMenuItem(this.stopItem);
    this.drawingClearItem=new PopupMenu.PopupMenuItem('清除 Freefall 标记');
    this.drawingClearItem.visible=false;this.panel.menu.addMenuItem(this.drawingClearItem);
    this.drawingClearItem.connect('activate',()=>this._clearDrawingUser());
    this.panel.menu.connect('open-state-changed',(_menu,open)=>{
      if(open)this.selected=this.scope.selection();this._label();
    });
    this.approve.connect('activate',()=>{
      if(this.desktop.pending()){
        if(!this.desktop.request.modal&&this._desktopConsentEnvironment()&&this.desktop.approve())this._watchDesktopGeometry();
        this._label();return;
      }
      const selected=this.selected;
      if(this.scope.approve(selected)){
        try {this._bindWindow(selected.window);} catch {this.scope.retire();}
      }
      this.selected=null;this._label();
    });
    this.stopItem.connect('activate',()=>{this._dropPortalDrawing();this.scope.retire();this.desktop.retire();this._unwatchDesktopGeometry();this._label();});
    Main.panel.addToStatusArea('kouwen-scoped-window',this.panel);
    this.focusSignal=global.display.connect('notify::focus-window',()=>{
      this.scope.current();this.desktop.bump();this._label();
    });
    this.modeSignal=Main.sessionMode.connect('updated',()=>{
      this.scope.current();if(Main.sessionMode.isLocked||Main.sessionMode.isGreeter){this._dropPortalDrawing();this.desktop.retire();this._unwatchDesktopGeometry();}else this.desktop.bump();this._label();
    });
    this.impl=Gio.DBusExportedObject.wrapJSObject(IFACE,this);
    this.impl.export(Gio.DBus.session,PATH);
    // Never replace an existing bus owner; client independently verifies the
    // same unique name as the actual system GNOME Shell process.
    this.name=Gio.bus_own_name_on_connection(Gio.DBus.session,DEST,Gio.BusNameOwnerFlags.NONE,
      null,()=>{this._dropPortalDrawing();this.scope?.retire();this.desktop?.retire();this._unwatchDesktopGeometry();this._label();});
    this._label();
  }
  _label() {
    if(!this.panel)return;
    if(this.drawingClearItem)this.drawingClearItem.visible=Boolean(this.drawing?.layer?.store?.items?.length||this.portalDrawing?.layer?.store?.items?.length);
    if(this.desktop?.pending()||this.desktop?.active()){
      const pending=this.desktop.pending();this.hint.label.text=pending?`叩问电脑操作保护请求：${this.desktop.request.code}。核对本机提示。`:'叩问电脑操作保护已开启 · 可停止';
      this.approve.label.text=this.desktop.request.modal?'请在系统授权窗口确认':'允许本次桌面保护';this.approve.setSensitive(pending&&!this.desktop.request.modal);this.stopItem.setSensitive(true);this.panel.visible=true;return;
    }
    if(this.portalDrawing){this.hint.label.text='Freefall 屏幕标记（仅呈现）';this.approve.setSensitive(false);this.stopItem.setSensitive(false);this.panel.visible=Boolean(this.portalDrawing.layer.store.items.length);return;}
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
  // Original Version 3 API stays byte-compatible. Separate version for the
  // new metadata-only full-desktop protection (no second capture/input engine).
  GetVersion(){return 3;}
  GetDesktopPolicyVersion(){return 3;}
  GetDrawingVersion(){return 1;}
  _desktopSample(){
    const overview=Main.overview.visible===true;
    if(Main.sessionMode.isLocked||Main.sessionMode.isGreeter||!Meta.is_wayland_compositor()||global.display.get_n_monitors()!==1
        ||Main.overview.animationInProgress||Main.modalCount>(overview?1:0)||Main.layoutManager.modalDialogGroup.get_children().some(a=>a.visible&&a.mapped))return null;
    const m=global.display.get_monitor_geometry(0),work=global.workspace_manager.get_active_workspace();
    const fields=r=>[r.x,r.y,r.width,r.height];
    const actorRect=a=>{const [x,y]=a.get_transformed_position(),[w,h]=a.get_transformed_size();return[x,y,w,h];};
    const windows=[];const focus=overview?null:global.display.focus_window;
    if(overview&&(global.window_group.visible||global.top_window_group.visible))return null;
    for(const actor of overview?[]:global.get_window_actors()){
      const w=actor.meta_window;if(!w||!actor.visible||w.minimized||!w.located_on_workspace(work))continue;
      windows.push({id:w.get_stable_sequence(),pid:w.get_pid(),app:w.get_gtk_application_id(),kind:w.get_wm_class(),title:w.get_title(),rect:fields(w.get_frame_rect()),actorRect:actorRect(actor),focus:w===focus});
    }
    // GNOME Shell 46.2 messageTray._bannerBin is the real notification
    // banner actor. Its actual transformed bounds and our own UI are local masks.
    const chrome=[];const banner=Main.messageTray?._bannerBin;
    if(!banner)return null;
    for(const a of [banner,this.panel,this.panel?.menu?.actor]){
      if(a?.visible&&a.mapped){const r=actorRect(a);if(r[2]>0&&r[3]>0)chrome.push(r);}
    }
    if(overview){
      // GNOME overview contains transformed WINDOW CLONES, so original frame
      // rectangles cannot protect sensitive thumbnails. Mask actual workspace
      // and search-results actors; leave the application grid/dash visible so
      // a new application can still be launched visually.
      const controls=Main.overview._overview?.controls;
      if(!controls?._workspacesDisplay||!controls?._thumbnailsBox||!controls?.searchController)return null;
      for(const a of [controls._workspacesDisplay,controls._thumbnailsBox,controls.searchController]){
        if(a.visible&&a.mapped&&a.get_paint_opacity()>0){const r=actorRect(a);if(r[2]>0&&r[3]>0)chrome.push(r);}
      }
    }
    return {monitor:fields(m),windows,chrome,shellOverview:overview};
  }
  _watchDesktopGeometry(){
    this._unwatchDesktopGeometry();
    const on=(obj,name,fn,list)=>{const id=obj.connect(name,fn);list.push([obj,id]);};
    const watchWindow=w=>{
      if(!w||this.desktopWindows.has(w))return;
      const ids=[];this.desktopWindows.set(w,ids);
      const actor=w.get_compositor_private();
      if(actor)for(const sig of ['notify::visible','notify::allocation','notify::translation-x','notify::translation-y','notify::scale-x','notify::scale-y'])on(actor,sig,()=>this.desktop.bump(),ids);
      for(const signal of ['unmanaged','size-changed','position-changed','workspace-changed','notify::minimized','notify::title','notify::wm-class']){
        on(w,signal,()=>{this.desktop.bump();if(signal==='unmanaged'){const row=this.desktopWindows.get(w)??[];this.desktopWindows.delete(w);for(const [o,id]of row){try{o.disconnect(id);}catch{}}}},ids);
      }
    };
    try{
      for(const actor of global.get_window_actors())watchWindow(actor.meta_window);
      on(global.display,'window-created',(_d,w)=>{this.desktop.bump();try{watchWindow(w);}catch{this.desktop.retire();}},this.desktopSignals);
      on(global.workspace_manager,'active-workspace-changed',()=>this.desktop.bump(),this.desktopSignals);
      on(Main.layoutManager,'monitors-changed',()=>{this.desktop.retire();this._unwatchDesktopGeometry();},this.desktopSignals);
      for(const a of [Main.messageTray._bannerBin,this.panel,this.panel.menu.actor]){for(const sig of ['notify::visible','notify::allocation','notify::opacity'])on(a,sig,()=>this.desktop.bump(),this.desktopSignals);}
      for(const sig of ['child-added','child-removed'])on(Main.layoutManager.modalDialogGroup,sig,()=>this.desktop.bump(),this.desktopSignals);
      for(const signal of ['showing','shown','hiding','hidden'])on(Main.overview,signal,()=>this.desktop.bump(),this.desktopSignals);
      const controls=Main.overview._overview?.controls;
      if(!controls?._workspacesDisplay||!controls?._thumbnailsBox||!controls?.searchController)throw Error('overview protection missing');
      for(const a of [controls._workspacesDisplay,controls._thumbnailsBox,controls.searchController])for(const sig of ['notify::visible','notify::allocation','notify::opacity'])on(a,sig,()=>this.desktop.bump(),this.desktopSignals);
    }catch{this.desktop.retire();this._unwatchDesktopGeometry();}
  }
  _unwatchDesktopGeometry(){
    for(const [obj,id]of this.desktopSignals??[]){try{obj.disconnect(id);}catch{}}
    this.desktopSignals=[];
    for(const ids of this.desktopWindows?.values()??[]){for(const [obj,id]of ids){try{obj.disconnect(id);}catch{}}}
    this.desktopWindows?.clear();
  }
  _desktopConsentEnvironment(){
    return !Main.sessionMode.isLocked&&!Main.sessionMode.isGreeter&&Meta.is_wayland_compositor()&&global.display.get_n_monitors()===1;
  }
  _closeDesktopConsent(){
    const saved=this.desktopConsent;this.desktopConsent=null;
    if(saved)try{saved.dialog.close();}catch{try{saved.dialog.destroy();}catch{}}
  }
  _openDesktopConsent(request,goal,recovery){
    const description=desktopConsentText(request.code,recovery);
    if(!description||!validDesktopConsent(goal,recovery)||!this._desktopConsentEnvironment()||this.desktopConsent||Main.modalCount!==0)return false;
    let dialog;
    try{
      dialog=new ModalDialog.ModalDialog({styleClass:'message-dialog'});
      dialog.contentLayout.add_child(new Dialog.MessageDialogContent({title:'叩问 · 开启电脑操作',description}));
      const proposal=new St.Label({text:'本次目标（请核对）：\n'+goal,x_expand:true});
      proposal.clutter_text.line_wrap=true;
      const contents=new St.BoxLayout({vertical:true,x_expand:true});contents.add_child(proposal);
      const scroll=new St.ScrollView({child:contents,x_expand:true,style:'max-height: 180px;',
        hscrollbar_policy:St.PolicyType.NEVER,vscrollbar_policy:St.PolicyType.AUTOMATIC});
      dialog.contentLayout.add_child(scroll);
      const saved={request,dialog};this.desktopConsent=saved;
      const current=()=>this.desktopConsent===saved&&this.desktop.request===request&&this.desktop.pending();
      const deny=()=>{if(current())this.desktop.retire();};
      dialog.addButton({label:'暂不开启',key:Clutter.KEY_Escape,action:deny,default:true});
      dialog.addButton({label:'同意范围并开启',action:()=>{
        if(!current())return;
        if(this._desktopConsentEnvironment()&&this.desktop.approve(request,true)){
          this._watchDesktopGeometry();this._closeDesktopConsent();this._label();
        }else deny();
      }});
      const ended=()=>{
        if(this.desktopConsent!==saved)return;
        this.desktopConsent=null;
        if(this.desktop.request===request&&this.desktop.pending())this.desktop.retire();
      };
      dialog.connect('closed',ended);dialog.connect('destroy',ended);
      if(dialog.open()!==true){this.desktopConsent=null;dialog.destroy();return false;}
      return true;
    }catch{
      this.desktopConsent=null;try{dialog?.destroy();}catch{}return false;
    }
  }
  RequestDesktopPolicyAsync([code,excluded],invocation){this._requestDesktopPolicy(code,excluded,null,false,false,invocation);}
  RequestDesktopPolicyV2Async([code,excluded,goal,recovery],invocation){
    this._requestDesktopPolicy(code,excluded,goal,recovery,true,invocation);
  }
  _requestDesktopPolicy(code,excluded,goal,recovery,modal,invocation){
    const peer=invocation.get_sender();let accepted=false;
    if(!this.desktop.pending()&&!this.desktop.active()&&!['pending','active'].includes(this.scope.request?.phase)&&/^[0-9A-F]{6}$/.test(code)
        &&(!modal||(validDesktopConsent(goal,recovery)&&this._desktopConsentEnvironment()))){
      try{
        const [pid]=Gio.DBus.session.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus','GetConnectionUnixProcessID',new GLib.Variant('(s)',[peer]),new GLib.VariantType('(u)'),Gio.DBusCallFlags.NONE,250,null).deep_unpack();
        accepted=this.desktop.prepare(peer,code,pid,excluded,modal);
        if(accepted){
          if(this.desktopWatch)Gio.bus_unwatch_name(this.desktopWatch);
          this.desktopWatch=Gio.bus_watch_name_on_connection(Gio.DBus.session,peer,Gio.BusNameWatcherFlags.NONE,null,()=>{this.desktop.lost(peer);this._unwatchDesktopGeometry();});
          if(this.desktopTimer)GLib.source_remove(this.desktopTimer);
          this.desktopTimer=GLib.timeout_add(GLib.PRIORITY_DEFAULT,250,()=>{if(this.desktop.pending())this.desktop.state(peer);if(!this.desktop.pending()&&!this.desktop.active()){this.desktopTimer=0;return GLib.SOURCE_REMOVE;}return GLib.SOURCE_CONTINUE;});
          this._label();
          if(modal&&!this._openDesktopConsent(this.desktop.request,goal,recovery)){
            accepted=false;this.desktop.retire();this._unwatchDesktopGeometry();
          }
        }
      }catch{accepted=false;this.desktop.retire();}
    }
    invocation.return_value(new GLib.Variant('(b)',[accepted]));
  }
  // The selected registered desktop ID is supplied by the CURRENT local
  // authorized Task. No window list, window title, PID or arbitrary target
  // leaves Shell. Compare actual fresh Gio registration bytes with that ID.
  _registeredAppInfo(id,digest){
    if(typeof id!=='string'||id.length>255||!/^[A-Za-z0-9][A-Za-z0-9._-]*\.desktop$/.test(id)||
       typeof digest!=='string'||!/^[0-9a-f]{64}$/.test(digest))return null;
    try{
      const i=Gio.DesktopAppInfo.new(id);
      if(!i||i.get_id()!==id||!i.should_show()||i.get_boolean('Terminal'))return null;
      if(protectedRegisteredApp(id,i.get_display_name(),this.desktop.request.excluded))return null;
      const file=Gio.File.new_for_path(i.get_filename());
      const meta=file.query_info('standard::size,standard::type',Gio.FileQueryInfoFlags.NONE,null);
      if(meta.get_file_type()!==Gio.FileType.REGULAR||meta.get_size()<=0||meta.get_size()>4*1024*1024)return null;
      const [ok,bytes]=file.load_contents(null);
      return ok&&bytes.length===meta.get_size()&&GLib.compute_checksum_for_data(GLib.ChecksumType.SHA256,bytes)===digest?i:null;
    }catch{return null;}
  }
  _desktopAppCandidate(peer,id,digest){
    try{
      const state=this.desktop.state(peer);
      if(state.phase!=='active'||this.desktop.request?.peer!==peer)return null;
      const info=this._registeredAppInfo(id,digest),app=Shell.AppSystem.get_default().lookup_app(id);
      if(!info||!app||app.get_id()!==id)return null;
      const tracker=Shell.WindowTracker.get_default(),work=global.workspace_manager.get_active_workspace();
      const wins=app.get_windows(),focus=global.display.focus_window;
      const eligible=w=>{
        if(!w||tracker.get_window_app(w)?.get_id()!==id||w.get_monitor()!==0||!w.located_on_workspace(work)||
           w.get_window_type()!==Meta.WindowType.NORMAL)return false;
        const actor=w.get_compositor_private();
        if(!actor||actor.meta_window!==w)return false;
        return !protectedWindow({pid:w.get_pid(),app:w.get_gtk_application_id(),kind:w.get_wm_class(),title:w.get_title()},
           this.desktop.request.pid,this.desktop.request.excluded);
      };
      if(wins.includes(focus)&&eligible(focus)&&state.focus===focus.get_stable_sequence()&&!state.focus_masked)
        return {state:'focused',sample:state,window:focus,info};
      if(app.get_state()===Shell.AppState.RUNNING){
        // GNOME already orders windows by active workspace, visibility and
        // last user time. Select only this exact registered app's safe window.
        const candidate=wins.find(eligible);
        return candidate?{state:'existing',sample:state,info,window:candidate}:null;
      }
      if(app.get_state()===Shell.AppState.STOPPED&&wins.length===0)
        return {state:'absent',sample:state,info,window:null};
      return null; // STARTING or running without a safe existing window: never relaunch.
    }catch{return null;}
  }
  DesktopPolicyAppStateAsync([id,digest,prepare],invocation){
    const peer=invocation.get_sender();
    if(prepare===true&&this.desktop.request?.peer===peer)this.desktopAppPending=null;
    const c=this._desktopAppCandidate(peer,id,digest);
    let out={state:'unavailable',epoch:0,sampled_us:0,token:''};
    if(c){
      let token='';
      if(prepare===true&&['existing','absent'].includes(c.state)){
        token=GLib.uuid_string_random().replace(/-/g,'');
        this.desktopAppPending={peer,id,digest,token,request:this.desktop.request,epoch:c.sample.epoch,state:c.state,window:c.window};
      }
      out={state:c.state,epoch:c.sample.epoch,sampled_us:c.sample.sampled_us,token};
    }
    invocation.return_value(new GLib.Variant('(s)',[JSON.stringify(out)]));
  }
  DesktopPolicyApplyAppAsync([token,deadline],invocation){
    const peer=invocation.get_sender(),saved=this.desktopAppPending;
    let out='not_sent',attempted=false;
    // Same authorized peer + original scope + one-use selection token only.
    if(saved&&saved.peer===peer&&saved.token===token&&this.desktop.request===saved.request){
      this.desktopAppPending=null;
      try{
        const c=this._desktopAppCandidate(peer,saved.id,saved.digest);
        const now=GLib.get_monotonic_time();
        if(c&&c.state===saved.state&&c.window===saved.window&&c.sample.epoch===saved.epoch&&
           Number.isSafeInteger(deadline)&&deadline>now&&deadline-now<=20000){
          if(c.state==='existing'){
            attempted=true;
            // Meta.Window.activate is the official single-window operation;
            // Shell.App.activate_window raises all app windows/transients.
            c.window.activate(global.get_current_time());out='submitted_existing';
          }else if(c.state==='absent'){
            // GNOME's real Shell launch context/Gio activation; no shell,
            // argv, URI, path, or generated focus timestamp.
            const context=global.create_app_launch_context(global.get_current_time(),-1);
            if(GLib.get_monotonic_time()<deadline){
              attempted=true;out=c.info.launch([],context)?'submitted_launch':'unknown';
            }
          }
        }
      }catch{out=attempted?'unknown':'not_sent';}
    }
    invocation.return_value(new GLib.Variant('(s)',[out]));
  }
  _dropDrawing(){
    const d=this.drawing;this.drawing=null;
    if(d){try{d.layer.destroy();}catch{}}
  }
  _clearDrawingUser(){
    const portal=this.portalDrawing,d=this.drawing??portal;
    if(!d||d===portal&&!this.portalDrawingOwner.state(d.lease)||d!==portal&&(!this.desktop.active()||this.desktop.request!==d.scope))return;
    const ids=d.layer.store.items.map(i=>i.id).filter(id=>typeof id==='string');
    d.layer.clear(false);
    if(!d.layer.detached)try{Gio.DBus.session.emit_signal(d.peer,PATH,DEST,'DesktopDrawCleared',new GLib.Variant('(sas)',[d.token,ids]));}catch{}
    this._label();
  }
  // Real OS/D-Bus credentials, not a caller-supplied PID or claimed app ID.
  // The systemd user manager's own unit lookup is the same app scope used
  // by the original Freefall Portal restore identity. No desktop authority
  // is inferred from this presentation-only app identity.
  _portalDrawIdentity(peer){
    const bus=Gio.DBus.session;
    const dbus=(method,sig,args,out)=>bus.call_sync('org.freedesktop.DBus','/org/freedesktop/DBus','org.freedesktop.DBus',method,new GLib.Variant(sig,args),new GLib.VariantType(out),Gio.DBusCallFlags.NONE,200,null).deep_unpack()[0];
    const pid=dbus('GetConnectionUnixProcessID','(s)',[peer],'(u)'),uid=dbus('GetConnectionUnixUser','(s)',[peer],'(u)');
    const shellUid=dbus('GetConnectionUnixUser','(s)',[bus.get_unique_name()], '(u)');
    const managerPeer=dbus('GetNameOwner','(s)',['org.freedesktop.systemd1'],'(s)');
    const unitPath=bus.call_sync(managerPeer,'/org/freedesktop/systemd1','org.freedesktop.systemd1.Manager','GetUnitByPID',new GLib.Variant('(u)',[pid]),new GLib.VariantType('(o)'),Gio.DBusCallFlags.NONE,250,null).deep_unpack()[0];
    const unit=bus.call_sync(managerPeer,unitPath,'org.freedesktop.DBus.Properties','Get',new GLib.Variant('(ss)',['org.freedesktop.systemd1.Unit','Id']),new GLib.VariantType('(v)'),Gio.DBusCallFlags.NONE,250,null).get_child_value(0).get_variant().deep_unpack();
    const app=Gio.DesktopAppInfo.new(APP_ID+'.desktop');
    if(!app||app.get_id()!==APP_ID+'.desktop'||dbus('GetNameOwner','(s)',['org.freedesktop.systemd1'],'(s)')!==managerPeer)return null;
    return {peer,pid,uid,shellUid,managerPeer,unitPath,unit,appId:APP_ID};
  }
  GetPortalDrawingVersion(){return 1;}
  _dropPortalDrawing(){
    const d=this.portalDrawing;this.portalDrawing=null;
    if(d){this.portalDrawingOwner.retire(d.lease);try{Gio.bus_unwatch_name(d.watch);}catch{}try{d.layer.destroy();}catch{}}
    this._label();
  }
  PortalDrawBeginAsync([token,geometry,source],invocation){
    const peer=invocation.get_sender(),old=this.portalDrawing;let ok=false,epoch=0;
    if(!this.drawing&&(!old||old.peer===peer&&old.layer.detached&&this.portalDrawingOwner.current(old.lease,peer,old.token))){
      if(old)this._dropPortalDrawing();
      const lease=this.portalDrawingOwner.begin(peer,token,geometry,source);
      if(lease){let layer,watch=0;
        try{
          layer=new ShellDrawing({parent:Main.uiGroup,modal:Main.layoutManager.modalDialogGroup,monitor:lease.monitor,
            readState:()=>this.portalDrawingOwner.state(lease),onEmpty:()=>this._label()});
          watch=Gio.bus_watch_name_on_connection(Gio.DBus.session,peer,Gio.BusNameWatcherFlags.NONE,null,()=>{if(this.portalDrawing?.lease===lease)this._dropPortalDrawing();});
          if(layer.ready()&&this.portalDrawingOwner.current(lease,peer,token)){
            this.portalDrawing={peer,token,lease,layer,watch};ok=true;epoch=lease.epoch;
          }
        }catch{}
        if(!ok){this.portalDrawingOwner.retire(lease);if(watch)try{Gio.bus_unwatch_name(watch);}catch{}try{layer?.destroy();}catch{}}
      }
    }
    this._label();invocation.return_value(new GLib.Variant('(bt)',[ok,epoch]));
  }
  PortalDrawSubmitAsync([encoded],invocation){
    const d=this.portalDrawing,peer=invocation.get_sender();let replied=false;
    const reply=ok=>{if(!replied){replied=true;invocation.return_value(new GLib.Variant('(b)',[ok===true]));this._label();}};
    try{
      if(!d||d.peer!==peer||typeof encoded!=='string'||encoded.length>65536)return reply(false);
      const r=JSON.parse(encoded);
      if(!r||Object.keys(r).sort().join(',')!=='args,epoch,shape,source,token,ttl'||r.epoch!==d.lease.epoch||JSON.stringify(r.source)!==JSON.stringify(d.lease.source)||
        r.ttl!==null&&(!Number.isSafeInteger(r.ttl)||r.ttl<0)||!this.portalDrawingOwner.current(d.lease,peer,r.token))return reply(false);
      d.layer.draw({shape:r.shape,args:r.args},r.source,r.epoch,r.ttl,reply);
    }catch{reply(false);}
  }
  PortalDrawFinishAsync([token,keep],invocation){
    const d=this.portalDrawing,peer=invocation.get_sender();
    const ok=Boolean(d&&typeof keep==='boolean'&&this.portalDrawingOwner.current(d.lease,peer,token));
    if(ok){if(keep)d.layer.finish(true);else this._dropPortalDrawing();this._label();}
    invocation.return_value(new GLib.Variant('(b)',[ok]));
  }
  DesktopDrawBeginAsync([token,epoch],invocation){
    const peer=invocation.get_sender(),state=this.desktop.state(peer);
    let ok=false;
    if(!this.portalDrawing&&state.phase==='active'&&Number.isSafeInteger(Number(epoch))&&state.epoch===Number(epoch)&&typeof token==='string'&&/^[a-f0-9]{32}$/.test(token)){
      // Existing authorization of the exact original peer and native lease.
      // An old same-task or unrelated peer may never replace a live board.
      if(!this.drawing||this.drawing.peer===peer&&this.drawing.layer.detached){
        this._dropDrawing();
        let layer;
        try{
          const scope=this.desktop.request;
          layer=new ShellDrawing({parent:Main.uiGroup,modal:Main.layoutManager.modalDialogGroup,monitor:state.monitor,
            readState:()=>this.desktop.request===scope?this.desktop.state(peer):null,
            onEmpty:()=>this._label()});
          if(layer.ready()&&this.desktop.request===scope&&this.desktop.active()){
            this.drawing={peer,token,scope,layer};ok=true;
          }else layer.destroy();
        }catch{try{layer?.destroy();}catch{}}
      }
    }
    invocation.return_value(new GLib.Variant('(b)',[ok]));
  }
  DesktopDrawSubmitAsync([encoded],invocation){
    const d=this.drawing,peer=invocation.get_sender();
    let replied=false;
    const reply=ok=>{if(!replied){replied=true;invocation.return_value(new GLib.Variant('(b)',[ok===true]));this._label();}};
    try{
      if(!d||d.peer!==peer||d.scope!==this.desktop.request||!this.desktop.active()||typeof encoded!=='string'||encoded.length>65536)return reply(false);
      const r=JSON.parse(encoded);
      if(!r||Object.keys(r).sort().join(',')!=='args,epoch,shape,source,token,ttl'||r.token!==d.token||
        !Number.isSafeInteger(r.epoch)||r.ttl!==null&&(!Number.isSafeInteger(r.ttl)||r.ttl<0))return reply(false);
      d.layer.draw({shape:r.shape,args:r.args},r.source,r.epoch,r.ttl,reply);
    }catch{reply(false);}
  }
  DesktopDrawFinishAsync([token,keep],invocation){
    const d=this.drawing;
    const ok=Boolean(d&&d.peer===invocation.get_sender()&&d.token===token&&d.scope===this.desktop.request&&typeof keep==='boolean');
    if(ok){if(keep)d.layer.finish(true);else this._dropDrawing();this._label();}
    invocation.return_value(new GLib.Variant('(b)',[ok]));
  }
  DesktopPolicyStateAsync(_,invocation){const out=this.desktop.state(invocation.get_sender());invocation.return_value(new GLib.Variant('(s)',[JSON.stringify(out)]));}
  StopDesktopPolicyAsync(_,invocation){const known=this.desktop.stop(invocation.get_sender());if(known)this._unwatchDesktopGeometry();invocation.return_value(new GLib.Variant('(b)',[known]));}

  RequestAsync([code],invocation){this._request(code,invocation,false);}
  RequestPointerCheckAsync([code],invocation){this._request(code,invocation,true);}
  RequestPointerMotionAsync([code],invocation){this._request(code,invocation,true,true);}
  PointerLocalAsync(_,invocation){
    const row=this.scope.localPoint(invocation.get_sender(),selectedLocal);
    invocation.return_value(new GLib.Variant('(buu)',row));
  }
  _request(code,invocation,pointer,motion=false){
    const peer=invocation.get_sender();
    const accepted=!this.desktop.pending()&&!this.desktop.active()&&this.scope.prepare(peer,code,pointer,motion);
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
    this.scope?.retire();this.desktop?.retire();this._dropDrawing();this._dropPortalDrawing();this._closeDesktopConsent();this._unwatchDesktopGeometry();this.selected=null;this._unbindWindow();
    if(this.desktopTimer)GLib.source_remove(this.desktopTimer);if(this.desktopWatch)Gio.bus_unwatch_name(this.desktopWatch);
    this.desktopTimer=this.desktopWatch=0;
    if(this.timer)GLib.source_remove(this.timer);
    if(this.watch)Gio.bus_unwatch_name(this.watch);
    if(this.focusSignal)global.display.disconnect(this.focusSignal);
    if(this.modeSignal)Main.sessionMode.disconnect(this.modeSignal);
    if(this.portalDrawMonitorSignal)Main.layoutManager.disconnect(this.portalDrawMonitorSignal);
    if(this.impl)this.impl.unexport();
    if(this.name)Gio.bus_unown_name(this.name);
    this.panel?.destroy();
    this.timer=this.watch=this.focusSignal=this.modeSignal=this.name=0;
    this.impl=this.panel=null;
    // A pending async capture retains the retired scope, never current authority.
  }
}
