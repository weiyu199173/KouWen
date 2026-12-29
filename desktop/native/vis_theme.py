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

def skin_dialog(Gtk,dialog):
    orb,panel=_NATIVE_CHOICE
    if not all(callable(getattr(dialog,n,None)) for n in ("set_name","set_opacity","get_screen","connect")):
        return dialog
    dialog.set_name("kw-vis-dialog");dialog.set_opacity(1.0)
    provider=Gtk.CssProvider();provider.load_from_data(native_menu_css(orb,panel))
    screen=dialog.get_screen()
    Gtk.StyleContext.add_provider_for_screen(screen,provider,gtk_priority(Gtk))
    dialog.connect("destroy",lambda *_:Gtk.StyleContext.remove_provider_for_screen(screen,provider))
    return dialog

def gtk_common(orb,panel,scope="#setup"):
    if scope not in ("#setup","#kw-vis-dialog","#kw-native-editor","#kw-vis-menu"):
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
#kw-native-editor #kw-native-input-line{{background-image:none;background-color:{t['surface']};color:{t['ink']};border:1px solid {t['border']};border-radius:{r['compactInput']}px;padding:0 5px 0 0;min-height:34px;}}
#kw-native-editor #kw-native-text,#kw-native-editor #kw-native-text:focus{{background-image:none;background-color:{t['surface']};color:{t['ink']};font-size:14px;border:0;outline:none;box-shadow:none;text-shadow:none;padding:0 13px;min-height:32px;}}
#kw-native-editor #kw-native-text placeholder{{color:{t['muted']};}}
#kw-native-editor #kw-native-send{{background-image:none;background-color:{t['primary']};color:{t['primaryInk']};border:0;box-shadow:none;text-shadow:none;font-size:18px;padding:0;margin:0;border-radius:{r['control']}px;min-width:26px;min-height:26px;}}
#kw-native-editor #kw-native-send label{{color:{t['primaryInk']};}}
#kw-native-editor #kw-native-send:hover{{background-image:none;background-color:{t['primaryHover']};color:{t['primaryInk']};}}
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
#kouwen-native-mic.kw-on {{background-image:none;background-color:{t['selected']};color:{t['accent']};border-color:{t['accent']};}}
#kouwen-native-mic.kw-pending,#kouwen-native-mic.kw-unknown,#kouwen-native-mic:disabled {{
 background-image:none;background-color:{t['disabledFill']};color:{t['disabledInk']};opacity:1;}}
#kouwen-native-mic:focus {{outline-style:solid;outline-width:2px;outline-color:{t['accent']};}}
#kouwen-native-mic.kw-contrast {{color:@theme_fg_color;background-image:none;background-color:@theme_bg_color;border:1px solid @theme_fg_color;}}
""".encode()

def native_menu_css(orb,panel):
    t=interface_theme(orb,panel);r=interface_geometry()["radius"]
    return (gtk_common(orb,panel,"#kw-vis-dialog")+f"""
#kw-vis-dialog headerbar,#kw-vis-dialog .titlebar{{background-image:none;background-color:{t['window']};color:{t['ink']};box-shadow:none;text-shadow:none;}}
#kw-vis-menu,menu#kw-vis-menu,menu#kw-vis-menu:backdrop{{background-image:none;background-color:{t['surface']};color:{t['ink']};border:1px solid {t['border']};border-radius:{r['card']}px;padding:5px;box-shadow:none;text-shadow:none;opacity:1;transition:none;}}
#kw-vis-menu menuitem,#kw-vis-menu menuitem label{{background-image:none;background-color:{t['surface']};color:{t['ink']};border-radius:{r['control']}px;box-shadow:none;text-shadow:none;opacity:1;transition:none;}}
#kw-vis-menu menuitem{{padding:7px 10px;}}
#kw-vis-menu menuitem:hover,#kw-vis-menu menuitem:hover label{{background-color:{t['selected']};color:{t['ink']};}}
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
