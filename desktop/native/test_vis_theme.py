"""Shared interface semantics; actual GTK priority check on the target desktop."""
import unittest
from desktop.native.vis_theme import interface_theme,interface_geometry,gtk_priority,gtk_common,native_editor_css,native_menu_css,native_mic_css,web_tokens_css

class VisThemeTests(unittest.TestCase):
    def test_shared_state_colors_and_rounding(self):
        def lum(c):
            rgb=[int(c[i:i+2],16)/255 for i in (1,3,5)]
            return sum(w*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4) for w,v in zip((.2126,.7152,.0722),rgb))
        def contrast(a,b):
            x,y=sorted((lum(a),lum(b)));return (y+.05)/(x+.05)
        self.assertEqual(interface_geometry()["radius"],{"control":12,"card":16,"window":24,"compactInput":18,"action":20})
        for orb in ("black","white","silver","inferno"):
            for panel in ("light","dark"):
                with self.subTest(orb=orb,panel=panel):
                    t=interface_theme(orb,panel)
                    for paper,ink in (("window","ink"),("window","muted"),("surface","ink"),("control","ink"),
                                      ("hover","ink"),("selected","ink"),("selected","accent"),
                                      ("primary","primaryInk"),("primaryHover","primaryInk"),
                                      ("disabledFill","disabledInk"),("dangerFill","danger")):
                        self.assertGreaterEqual(contrast(t[paper],t[ink]),4.5,(paper,ink))
                    for css in (gtk_common(orb,panel),native_editor_css(orb,panel).decode(),native_menu_css(orb,panel).decode()):
                        self.assertIn("background-image:none",css)
                        self.assertIn(t["ink"],css)
                        self.assertIn(t["primaryInk"],css)
    def test_generated_web_tokens_exact(self):
        from pathlib import Path
        from desktop.native.vis_theme import SOURCE
        p=SOURCE.parents[2]/"desktop/pet/web/vis-interface.css"
        self.assertEqual(p.read_text(),web_tokens_css())
    def test_film_typography_is_shared_not_another_skin(self):
        from desktop.native.vis_theme import interface_geometry
        from desktop.qa.native_startup_guide import wizard_css
        f=interface_geometry()["font"]
        self.assertEqual((f["displayFamily"],f["bodyFamily"],f["monoFamily"]),("Noto Serif CJK SC","Noto Sans CJK SC","DejaVu Sans Mono"))
        css=wizard_css("inferno","dark").decode()
        self.assertIn('font-family:"Noto Serif CJK SC",serif',css)
        self.assertIn('font-family:"Noto Sans CJK SC",sans-serif',css)
        self.assertIn('border-radius:20px',css)
        self.assertIn('--kw-vis-display-font:"Noto Serif CJK SC",serif',web_tokens_css())
    def test_real_gtk_user_theme_cannot_override_opaque_wizard(self):
        try:
            import gi
            gi.require_version("Gtk","3.0");gi.require_version("Gdk","3.0")
            from gi.repository import Gtk,Gdk
            init=Gtk.init_check(None)
            if not (init[0] if isinstance(init,tuple) else init):self.skipTest("No GTK display")
        except (ImportError,ValueError):self.skipTest("GTK unavailable")
        from desktop.qa.native_startup_guide import wizard_css,RadioTiles,PALETTES
        self.assertGreater(gtk_priority(Gtk),Gtk.STYLE_PROVIDER_PRIORITY_USER)
        p=Gtk.CssProvider();p.load_from_data(wizard_css("inferno","dark"))
        screen=Gdk.Screen.get_default();Gtk.StyleContext.add_provider_for_screen(screen,p,gtk_priority(Gtk))
        win=Gtk.Window();win.set_name("setup");win.get_style_context().add_class("csd")
        header=Gtk.HeaderBar();header.set_name("kw-wizard-header");win.set_titlebar(header)
        box=Gtk.Box();win.add(box);normal=Gtk.Button(label="选择");primary=Gtk.Button(label="继续")
        primary.get_style_context().add_class("suggested-action");box.pack_start(normal,True,True,0);box.pack_start(primary,True,True,0)
        choices=RadioTiles(Gtk,PALETTES,"inferno",swatches={k:"swatch-"+k for k,_ in PALETTES})
        box.pack_start(choices.widget,True,True,0)
        def hx(c):return "#"+"".join(f"{round(v*255):02x}" for v in (c.red,c.green,c.blue))
        try:
            win.realize();normal.realize();primary.realize();selected=choices.buttons["inferno"];selected.realize()
            for panel in ("dark","light"):
                t=interface_theme("inferno",panel);p.load_from_data(wizard_css("inferno",panel))
                for w in (win,header,normal,primary,selected):w.get_style_context().invalidate()
                while Gtk.events_pending():Gtk.main_iteration_do(False)
                for w,expected in ((win,t["window"]),(header,t["window"]),(normal,t["control"]),(primary,t["primary"])):
                    c=w.get_style_context().get_background_color(Gtk.StateFlags.NORMAL)
                    self.assertEqual(hx(c),expected);self.assertAlmostEqual(c.alpha,1,places=3)
                c=header.get_style_context().get_background_color(Gtk.StateFlags.BACKDROP)
                self.assertEqual(hx(c),t["window"]);self.assertAlmostEqual(c.alpha,1,places=3)
                self.assertEqual(hx(primary.get_style_context().get_color(Gtk.StateFlags.NORMAL)),t["primaryInk"])
                self.assertEqual(hx(primary.get_child().get_style_context().get_color(Gtk.StateFlags.NORMAL)),t["primaryInk"])
                c=selected.get_style_context().get_background_color(Gtk.StateFlags.CHECKED)
                self.assertEqual(hx(c),t["selected"]);self.assertAlmostEqual(c.alpha,1,places=3)
        finally:win.destroy();Gtk.StyleContext.remove_provider_for_screen(screen,p)

    def test_real_native_editor_and_menu_match_same_opaque_material(self):
        try:
            import gi
            gi.require_version("Gtk","3.0");gi.require_version("Gdk","3.0")
            from gi.repository import Gtk,Gdk
            init=Gtk.init_check(None)
            if not (init[0] if isinstance(init,tuple) else init):self.skipTest("No GTK display")
        except (ImportError,ValueError):self.skipTest("GTK unavailable")
        p=Gtk.CssProvider()
        screen=Gdk.Screen.get_default();Gtk.StyleContext.add_provider_for_screen(screen,p,gtk_priority(Gtk))
        dialog=Gtk.Dialog();dialog.set_name("kw-native-editor")
        row=Gtk.Box();row.set_name("kw-native-input-line")
        entry=Gtk.Entry();entry.set_name("kw-native-text")
        send=Gtk.Button(label="↑");send.set_name("kw-native-send")
        row.pack_start(entry,True,True,0);row.pack_end(send,False,False,0);dialog.get_content_area().add(row)
        menu=Gtk.Menu();menu.set_name("kw-vis-menu");item=Gtk.MenuItem(label="启动设置");menu.append(item)
        def hx(c):return "#"+"".join(f"{round(v*255):02x}" for v in (c.red,c.green,c.blue))
        try:
            for panel in ("light","dark"):
                t=interface_theme("inferno",panel)
                p.load_from_data(native_editor_css("inferno",panel)+native_menu_css("inferno",panel))
                for w in (dialog,row,entry,send,menu,item):w.get_style_context().invalidate()
                while Gtk.events_pending():Gtk.main_iteration_do(False)
                for w,want in ((dialog,t["surface"]),(row,t["surface"]),(entry,t["surface"]),(send,t["primary"]),(menu,t["surface"]),(item,t["surface"])):
                    c=w.get_style_context().get_background_color(Gtk.StateFlags.NORMAL)
                    self.assertEqual(hx(c),want);self.assertAlmostEqual(c.alpha,1,places=3)
                self.assertEqual(hx(send.get_child().get_style_context().get_color(Gtk.StateFlags.NORMAL)),t["primaryInk"])
                self.assertEqual(hx(entry.get_style_context().get_color(Gtk.StateFlags.NORMAL)),t["ink"])
        finally:
            menu.destroy();dialog.destroy();Gtk.StyleContext.remove_provider_for_screen(screen,p)

    def test_real_mic_uses_all_shared_palette_states(self):
        try:
            import gi
            gi.require_version("Gtk","3.0");gi.require_version("Gdk","3.0")
            from gi.repository import Gtk,Gdk
            init=Gtk.init_check(None)
            if not (init[0] if isinstance(init,tuple) else init):self.skipTest("No GTK display")
        except (ImportError,ValueError):self.skipTest("GTK unavailable")
        p=Gtk.CssProvider();screen=Gdk.Screen.get_default()
        Gtk.StyleContext.add_provider_for_screen(screen,p,gtk_priority(Gtk))
        win=Gtk.Window();button=Gtk.Button();button.set_name("kouwen-native-mic");win.add(button)
        cs=button.get_style_context();cs.add_class("kw-compact");win.realize();button.realize()
        def hx(c):return "#"+"".join(f"{round(v*255):02x}" for v in (c.red,c.green,c.blue))
        try:
            for panel in ("light","dark"):
                for orb in ("black","white","silver","inferno"):
                    t=interface_theme(orb,panel);p.load_from_data(native_mic_css(orb,panel))
                    for glyph,paper,ink in (("off","control","ink"),("on","selected","accent"),("pending","disabledFill","disabledInk"),("unknown","disabledFill","disabledInk")):
                        for cls in ("kw-off","kw-on","kw-pending","kw-unknown"):cs.remove_class(cls)
                        cs.add_class("kw-"+glyph);cs.invalidate()
                        while Gtk.events_pending():Gtk.main_iteration_do(False)
                        c=cs.get_background_color(Gtk.StateFlags.NORMAL)
                        self.assertEqual(hx(c),t[paper]);self.assertAlmostEqual(c.alpha,1,places=3)
                        self.assertEqual(hx(cs.get_color(Gtk.StateFlags.NORMAL)),t[ink])
        finally:win.destroy();Gtk.StyleContext.remove_provider_for_screen(screen,p)
