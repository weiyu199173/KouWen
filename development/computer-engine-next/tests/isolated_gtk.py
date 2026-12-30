"""External blank Xvfb target. Never use an existing display or real input."""
import os
import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk, Gdk
assert os.environ["DISPLAY"] == ":184" and os.environ["KOUWEN_ANNOTATION_ISOLATED_XVFB"]=="yes"
window=Gtk.Window()
window.set_decorated(False)
window.set_default_size(1440,900)
box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
window.add(box)
bar=Gtk.Toolbar()
item=Gtk.ToolItem()
entry=Gtk.SearchEntry()
entry.set_input_purpose(Gtk.InputPurpose.URL)
entry.set_size_request(640,60)
item.add(entry)
bar.insert(item,0)
box.pack_start(bar,False,False,0)
box.pack_start(Gtk.DrawingArea(),True,True,0)
window.show_all()
window.get_window().focus(Gdk.CURRENT_TIME)
entry.grab_focus()
entry.connect("changed",lambda e: print("fixture matched",e.get_text()=="test",flush=True))
entry.connect("activate",lambda e: print("activated",e.get_text()=="test",flush=True))
Gtk.main()
