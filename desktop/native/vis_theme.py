"""Single source of readable, opaque KouWen interface material.
Optical canvas/carrier are deliberately excluded. Framework adapters use the
owner-selected palette and reading mode, never desktop colors or user CSS.
"""
from __future__ import annotations
import json
from functools import lru_cache
from pathlib import Path
import re

SOURCE=Path(__file__).resolve().parents[2]/"docs/echo/tokens.json"

@lru_cache(maxsize=1)
def _interface():
    obj=json.loads(SOURCE.read_text(encoding="utf-8"))["interface"]
    if obj["spacing"]!=4 or obj["radius"]!={"control":12,"card":16,"window":24,"compactInput":18,"action":20}:
        raise ValueError("VIS geometry")
    for value in list(obj["panels"].values())+[v for a in obj["accents"].values() for v in a.values()]:
        if any(not isinstance(v,str) or not re.fullmatch(r"#[0-9a-fA-F]{6}",v) for v in value.values()):
            raise ValueError("opaque VIS tokens required")
    return obj

def interface_theme(orb="black",panel="light"):
    d=_interface();panel=panel if panel in d["panels"] else "light";orb=orb if orb in d["accents"] else "black"
    return {**d["panels"][panel],**d["accents"][orb][panel]}

def interface_geometry():
    d=_interface()
    return {"spacing":d["spacing"],"radius":dict(d["radius"]),"font":dict(d["font"])}

def gtk_priority(Gtk):
    # Scoped exclusively to our widgets/process; do not edit the user's
    # system ~/.config/gtk-3.0/gtk.css. GTK USER priority otherwise wins.
    return Gtk.STYLE_PROVIDER_PRIORITY_USER+1

# Native process-local appearance only; no authority or user data.
_NATIVE_CHOICE=("black","light")

def set_native_theme(orb,panel):
    global _NATIVE_CHOICE
    _NATIVE_CHOICE=(orb if orb in ("black","white","silver","inferno") else "black",
                    panel if panel in ("light","dark") else "light")

def rounded_rects(width,height,radius):
    """Local logical pixel bands; no display, Python Cairo or images needed."""
    from math import ceil,sqrt
    w,h=int(width),int(height)
    r=max(0,min(int(radius),w//2,h//2))
    if w<=0 or h<=0:return ()
    top=[]
    for y in range(r):
        x=max(0,ceil(r-sqrt(r*r-(r-y-.5)**2)-.5))
        if top and top[-1][0]==x:
            left,start,span,count=top[-1]
            top[-1]=(left,start,span,count+1)
        else:top.append((x,y,w-2*x,1))
    middle=[(0,r,w,h-2*r)] if h>2*r else []
    return tuple(top+middle+[(x,h-y-count,span,count) for x,y,span,count in reversed(top)])

@lru_cache(maxsize=1)
def _xshape_writer(display_name):
    """Use the same system XShape as the pet; no optional gi-cairo module."""
    import atexit
    import ctypes as C
    from .x11_pet_shape import InputShape,Rect,bind
    channel=InputShape(display_name)
    atexit.register(channel.close)
    reset=bind(C.CDLL("libXext.so.6"),"XShapeCombineMask",None,
               [C.c_void_p,C.c_ulong,C.c_int,C.c_int,C.c_int,C.c_ulong,C.c_int])
    def write(xid,rects):
        # Only private GTK editor/menu/guide/dialog surfaces. Never someone
        # else's XID; never use this on the transparent desktop pet.
        if rects is None:
            for kind in (0,2):reset(channel.display,xid,kind,0,0,0,0)
        else:
            rows=(Rect*len(rects))(*(Rect(*v) for v in rects))
            for kind in (0,2):channel.replace(channel.display,xid,kind,0,0,rows,len(rows),0,0)
        channel.sync(channel.display,0)
    return write

def round_native_surface(window,token):
    """A CSS radius alone doesn't clip a GTK3 X11 toplevel's painted pixels."""
    if not all(callable(getattr(window,n,None)) for n in
               ("get_realized","get_visual","set_visual","get_window","connect")):
        return
    from gi.repository import Gdk
    radius=interface_geometry()["radius"][token]
    if not window.get_realized():
        visual=window.get_screen().get_rgba_visual()
        if visual is not None:window.set_visual(visual)
    last=None
    def update(widget,*_):
        nonlocal last
        surface=widget.get_window()
        if surface is None or not surface.get_display().supports_shapes():return
        # X11 GTK may report is_shaped() even with a rectangular server-side
        # bounding region prior to map. Apply the bounding and input masks
        # on the actual private X window, including after GTK's first map.
        from gi.repository import GdkX11
        if not isinstance(surface,GdkX11.X11Window):return
        w,h=surface.get_width(),surface.get_height();scale=surface.get_scale_factor()
        if min(w,h)<=1:return
        square=bool(surface.get_state() & (Gdk.WindowState.MAXIMIZED|Gdk.WindowState.FULLSCREEN|Gdk.WindowState.TILED))
        key=(surface,w,h,scale,square,widget.get_mapped())
        if key==last:return
        rects=None if square else rounded_rects(w*scale,h*scale,radius*scale)
        display=surface.get_display()
        # The GTK connection must create the XID before the shape connection
        # is allowed to use it. No desktop data or display pixels are read.
        display.sync()
        _xshape_writer(display.get_name())(surface.get_xid(),rects)
        last=key
    window.connect_after("realize",update)
    window.connect_after("map",update)
    window.connect_after("size-allocate",update)
    window.connect_after("configure-event",update)
    window.connect_after("window-state-event",update)
    if window.get_realized():update(window)

def skin_menu_shell(Gtk,menu):
    """GTK menus have a separate popup Gtk.Window, including each submenu."""
    menu.set_name("kw-vis-menu")
    top=menu.get_toplevel()
    if isinstance(top,Gtk.Window):
        top.set_name("kw-vis-menu-window")
        round_native_surface(top,"card")
    return menu

def skin_dialog(Gtk,dialog):
    orb,panel=_NATIVE_CHOICE
    if not all(callable(getattr(dialog,n,None)) for n in ("set_name","set_opacity","get_screen","connect")):
        return dialog
    dialog.set_name("kw-vis-dialog");dialog.set_opacity(1.0)
    round_native_surface(dialog,"window")
    provider=Gtk.CssProvider();provider.load_from_data(native_menu_css(orb,panel))
    screen=dialog.get_screen()
    Gtk.StyleContext.add_provider_for_screen(screen,provider,gtk_priority(Gtk))
    dialog.connect("destroy",lambda *_:Gtk.StyleContext.remove_provider_for_screen(screen,provider))
    return dialog

def gtk_common(orb,panel,scope="#setup"):
    if scope not in ("#setup","#kw-vis-dialog","#kw-native-editor","#kw-vis-menu","#kw-conversation-window"):
        raise ValueError("unknown VIS scope")
    t=interface_theme(orb,panel);g=interface_geometry();r=g["radius"];f=g["font"]
    # Window materials are explicitly opaque and reset image/shadow/text
    # paint, even in backdrop/checked/hover/disabled states.
    return f"""
{scope} {{background-color:{t['window']};background-image:none;color:{t['ink']};font-family:"{f['bodyFamily']}",sans-serif;font-size:{f['body']}px;font-weight:{f['bodyWeight']};opacity:1;text-shadow:none;box-shadow:none;transition:none;border-radius:{r['window']}px;}}
{scope}.background,{scope}.background.csd,{scope}:backdrop{{background-color:{t['window']};background-image:none;color:{t['ink']};opacity:1;}}
{scope} decoration{{background-image:none;background-color:transparent;border-radius:{r['window']}px;border:1px solid {t['border']};box-shadow:0 12px 28px #00000020;}}
{scope} label{{color:{t['ink']};font-family:"{f['bodyFamily']}",sans-serif;font-weight:{f['bodyWeight']};text-shadow:none;opacity:1;transition:none;}}
{scope} label:disabled{{color:{t['disabledInk']};opacity:1;}}
{scope} button,{scope} button:not(.titlebutton),{scope} entry,{scope} combobox button{{background-image:none;background-color:{t['control']};color:{t['ink']};border:1px solid {t['border']};border-radius:{r['control']}px;box-shadow:none;text-shadow:none;opacity:1;transition:none;font-family:"{f['bodyFamily']}",sans-serif;font-weight:{f['controlWeight']};}}
{scope} button label,{scope} button:hover label,{scope} button:checked label{{color:{t['ink']};text-shadow:none;opacity:1;transition:none;}}
{scope} button:hover,{scope} button:not(.titlebutton):hover{{background-image:none;background-color:{t['hover']};color:{t['ink']};box-shadow:none;text-shadow:none;}}
{scope} button:active,{scope} button:checked,{scope} button:not(.titlebutton):active,{scope} button:not(.titlebutton):checked{{background-image:none;background-color:{t['selected']};color:{t['ink']};border-color:{t['accent']};box-shadow:none;text-shadow:none;}}
{scope} button:disabled,{scope} entry:disabled{{background-image:none;background-color:{t['disabledFill']};color:{t['disabledInk']};border-color:{t['border']};opacity:1;box-shadow:none;text-shadow:none;}}
{scope} button:disabled label{{color:{t['disabledInk']};opacity:1;text-shadow:none;}}
{scope} button:focus,{scope} entry:focus{{border-color:{t['accent']};box-shadow:0 0 0 1px {t['accent']};}}
{scope} entry selection{{background-color:{t['selected']};color:{t['ink']};}}
{scope} checkbutton check{{background-image:none;background-color:{t['control']};border:1px solid {t['border']};box-shadow:none;color:{t['ink']};}}
{scope} checkbutton check:checked{{background-image:none;background-color:{t['primary']};border-color:{t['primary']};color:{t['primaryInk']};}}
{scope} scale trough{{background-image:none;background-color:{t['border']};border:0;box-shadow:none;}}
{scope} scale highlight{{background-image:none;background-color:{t['accent']};box-shadow:none;}}
{scope} scale slider{{background-image:none;background-color:{t['control']};border:1px solid {t['accent']};box-shadow:none;}}
{scope} button.suggested-action,{scope} button.suggested-action:not(.titlebutton){{background-image:none;background-color:{t['primary']};color:{t['primaryInk']};border-color:{t['primary']};border-radius:{r['action']}px;box-shadow:none;}}
{scope} button.suggested-action label{{color:{t['primaryInk']};}}
{scope} button.suggested-action:hover{{background-image:none;background-color:{t['primaryHover']};color:{t['primaryInk']};}}
{scope} button.suggested-action:disabled{{background-image:none;background-color:{t['disabledFill']};color:{t['disabledInk']};border-color:{t['border']};}}
{scope} button.suggested-action:disabled label{{color:{t['disabledInk']};}}
"""

def native_editor_css(orb,panel):
    t=interface_theme(orb,panel);r=interface_geometry()["radius"]
    return (gtk_common(orb,panel,"#kw-native-editor")+f"""
#kw-native-editor,#kw-native-editor.background{{background-color:{t['surface']};border-radius:{r['compactInput']}px;border:0;}}
#kw-native-editor decoration{{background-image:none;background-color:transparent;border-radius:{r['compactInput']}px;box-shadow:none;border:0;}}
#kw-native-editor #kw-native-input-line{{background-image:none;background-color:{t['surface']};color:{t['ink']};border:1px solid {t['border']};border-radius:{r['compactInput']}px;padding:0 5px 0 0;min-height:34px;}}
#kw-native-editor #kw-native-text,#kw-native-editor #kw-native-text:focus{{background-image:none;background-color:{t['surface']};color:{t['ink']};font-size:14px;border:0;outline:none;box-shadow:none;text-shadow:none;padding:0 13px;min-height:32px;}}
#kw-native-editor #kw-native-text placeholder{{color:{t['muted']};}}
#kw-native-editor #kw-native-send{{background-image:none;background-color:{t['selected']};color:{t['accent']};border:1px solid transparent;box-shadow:none;text-shadow:none;font-size:16px;padding:0;margin:0;border-radius:14px;min-width:24px;min-height:24px;}}
#kw-native-editor #kw-native-send label{{color:{t['accent']};}}
#kw-native-editor #kw-native-send:hover,#kw-native-editor #kw-native-send:focus{{background-image:none;background-color:{t['selected']};color:{t['accent']};border-color:{t['accent']};}}
#kw-native-editor #kw-native-send:active{{background-color:{t['pressed']};color:{t['ink']};}}
#kw-native-editor #kw-native-send:active label{{color:{t['ink']};}}
#kw-native-editor #kw-native-send:disabled{{background-color:{t['disabledFill']};color:{t['disabledInk']};opacity:1;}}
#kw-native-editor #kw-native-send:disabled label{{color:{t['disabledInk']};}}
""").encode()

def native_mic_css(orb,panel):
    t=interface_theme(orb,panel);r=interface_geometry()["radius"]
    # The native trusted button replaces an invisible WebKit slot. Match
    # the shared material even when the system GTK theme paints gradients.
    return f"""
#kouwen-native-mic,#kouwen-native-mic.kw-compact {{
 padding:0;margin:0;min-width:0;min-height:0;
 background-image:none;background-color:{t['control']};color:{t['ink']};
 border:1px solid {t['border']};border-radius:{r['control']}px;
 box-shadow:none;text-shadow:none;opacity:1;transition:none;}}
#kouwen-native-mic:hover {{background-image:none;background-color:{t['hover']};}}
#kouwen-native-mic:active {{background-color:{t['pressed']};}}
#kouwen-native-mic.kw-on {{background-image:none;background-color:{t['primary']};color:{t['primaryInk']};border-color:{t['primary']};}}
#kouwen-native-mic.kw-on:hover,#kouwen-native-mic.kw-on:active {{background-color:{t['primaryHover']};color:{t['primaryInk']};border-color:{t['primaryHover']};}}
#kouwen-native-mic.kw-pending,#kouwen-native-mic.kw-unknown,#kouwen-native-mic:disabled {{
 background-image:none;background-color:{t['disabledFill']};color:{t['disabledInk']};opacity:1;}}
#kouwen-native-mic:focus {{outline-style:solid;outline-width:2px;outline-color:{t['accent']};}}
#kouwen-native-mic.kw-contrast {{color:@theme_fg_color;background-image:none;background-color:@theme_bg_color;border:1px solid @theme_fg_color;}}
""".encode()

def native_menu_css(orb,panel):
    t=interface_theme(orb,panel);r=interface_geometry()["radius"]
    return (gtk_common(orb,panel,"#kw-vis-dialog")+f"""
#kw-vis-dialog headerbar,#kw-vis-dialog .titlebar{{background-image:none;background-color:{t['window']};color:{t['ink']};box-shadow:none;text-shadow:none;}}
window#kw-vis-menu-window.background.popup,window#kw-vis-menu-window.background.popup:backdrop{{background-image:none;background-color:{t['surface']};color:{t['ink']};opacity:1;border:0;border-radius:{r['card']}px;box-shadow:none;}}
#kw-vis-menu-window decoration{{background-image:none;background-color:transparent;border:0;box-shadow:none;border-radius:{r['card']}px;}}
#kw-vis-menu,menu#kw-vis-menu,menu#kw-vis-menu:backdrop{{background-image:none;background-color:{t['surface']};color:{t['ink']};border:1px solid {t['border']};border-radius:{r['card']}px;padding:5px;box-shadow:none;text-shadow:none;opacity:1;transition:none;}}
#kw-vis-menu menuitem,#kw-vis-menu menuitem label{{background-image:none;background-color:{t['surface']};color:{t['ink']};border-radius:{r['control']}px;box-shadow:none;text-shadow:none;opacity:1;transition:none;}}
#kw-vis-menu menuitem{{padding:7px 10px;}}
#kw-vis-menu menuitem:backdrop,#kw-vis-menu menuitem:backdrop label,#kw-vis-menu menuitem arrow{{background-color:{t['surface']};color:{t['ink']};}}
#kw-vis-menu menuitem:hover,#kw-vis-menu menuitem:hover label,#kw-vis-menu menuitem:hover arrow{{background-color:{t['hover']};color:{t['ink']};}}
#kw-vis-menu menuitem.kw-choice-current,#kw-vis-menu menuitem.kw-choice-current label,#kw-vis-menu menuitem.kw-choice-current:hover,#kw-vis-menu menuitem.kw-choice-current:hover label{{background-color:{t['selected']};color:{t['accent']};}}
#kw-vis-menu menuitem:disabled label{{color:{t['disabledInk']};}}
#kw-vis-menu separator{{background-color:{t['border']};}}
""").encode()

def web_tokens_css():
    """Generated from this same JSON; only real UI surfaces consume vars."""
    rows=["/* Generated from docs/echo/tokens.json by desktop.native.vis_theme. Do not hand-edit. */"]
    geometry=interface_geometry();radius=geometry["radius"];fonts=geometry["font"]
    mapping={"surface":"fill","ink":"ink","muted":"muted","border":"edge","accent":"accent",
             "control":"control","hover":"hover","pressed":"pressed","primary":"primary",
             "primaryInk":"primary-ink","primaryHover":"primary-hover","selected":"selected",
             "disabledFill":"disabled-fill","disabledInk":"disabled-ink","danger":"danger",
             "dangerFill":"danger-fill","success":"success","window":"window"}
    for panel in ("light","dark"):
        for orb in ("black","white","silver","inferno"):
            t=interface_theme(orb,panel)
            selector=f'body[data-renderer=horizon][data-kw-panel-theme={panel}][data-kw-orb-palette={orb}]'
            if orb=="black":selector=f'body[data-renderer=horizon][data-kw-panel-theme={panel}],\n'+selector
            rows.append(selector+"{"+ "".join(f"--kw-readable-{v}:{t[k]};" for k,v in mapping.items())+
                        "".join(f"--kw-vis-{k}:{v}px;" for k,v in radius.items())+
                        f'--kw-vis-body-font:"{fonts["bodyFamily"]}",system-ui,sans-serif;--kw-vis-display-font:"{fonts["displayFamily"]}",serif;--kw-vis-mono-font:"{fonts["monoFamily"]}",monospace;--kw-vis-display-weight:{fonts["displayWeight"]};'+"}")
    rows.append("@media(forced-colors:active){body[data-renderer=horizon][data-kw-panel-theme]{"+
                "".join(f"--kw-readable-{v}:{'GrayText' if v in ('muted','disabled-ink') else 'Canvas' if v in ('fill','control','hover','pressed','disabled-fill','danger-fill','window','selected','primary-ink') else 'CanvasText'} !important;" for v in mapping.values())+"}}")
    return "\n".join(rows)+"\n"

if __name__=="__main__":
    (SOURCE.parents[2]/"desktop/pet/web/vis-interface.css").write_text(web_tokens_css(),encoding="utf-8")
