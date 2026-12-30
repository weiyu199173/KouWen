import gi
gi.require_version("Gtk","3.0")
from gi.repository import Gtk
from pathlib import Path
w=Gtk.Window(title='scope fixture entry');w.set_default_size(500,150);w.move(600,400)
e=Gtk.Entry();w.add(e)
def activate(e):
    v=e.get_text();Path('entry-receipt').write_text(str(len(v)) if v=='synthetic scope hello' else 'unexpected')
e.connect('activate',activate);w.connect('destroy',Gtk.main_quit);w.show_all();e.grab_focus();Gtk.main()
