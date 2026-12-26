"""Present the ORIGINAL Freefall confirm.request on the existing app UI.

Only the actual original Brain requests this. It is a native UI adapter,
not another risk model, per-action permission, or automatic approval.
"""
import threading
from .root_visual import _native_environment

def confirm_original_freefall_on_main(confirm_id,summary,current):
    if (type(confirm_id) is not str or not confirm_id or type(summary) is not str
            or not callable(current) or current() is not True):return False
    from gi.repository import Gtk,GLib
    done=threading.Event();result=[]
    def live():
        try:return not done.is_set() and current() is True
        except Exception:return False
    def display():
        if not live():done.set();return False
        dlg=Gtk.Dialog(title="Freefall · 确认操作",flags=Gtk.DialogFlags.MODAL)
        dlg.add_button("不执行",Gtk.ResponseType.CANCEL);dlg.add_button("执行",Gtk.ResponseType.OK)
        dlg.set_default_response(Gtk.ResponseType.CANCEL);dlg.set_keep_above(True)
        area=dlg.get_content_area();area.set_border_width(12)
        label=Gtk.Label(label=summary);label.set_line_wrap(True);label.set_max_width_chars(65);label.set_xalign(0)
        scroll=Gtk.ScrolledWindow();scroll.set_policy(Gtk.PolicyType.NEVER,Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(72);scroll.set_max_content_height(200);scroll.set_propagate_natural_height(True);scroll.add(label);area.pack_start(scroll,True,True,0)
        def update():
            if live():return True
            dlg.response(Gtk.ResponseType.CANCEL);return False
        timer=GLib.timeout_add(60,update)
        try:
            dlg.show_all();dlg.present()
            if dlg.run()==Gtk.ResponseType.OK and live():result.append(True)
        finally:
            if GLib.MainContext.default().find_source_by_id(timer) is not None:GLib.source_remove(timer)
            dlg.destroy();done.set()
        return False
    GLib.idle_add(display)
    while live():done.wait(.05)
    return bool(result) and current() is True
