"""Shared interface semantics; actual GTK priority check on the target desktop."""
import unittest
from desktop.native.vis_theme import interface_theme,interface_geometry,gtk_priority,gtk_common,native_editor_css,native_menu_css,native_mic_css,web_tokens_css,skin_menu_shell,round_native_surface,rounded_rects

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
        menu=skin_menu_shell(Gtk,Gtk.Menu());item=Gtk.MenuItem(label="启动设置");menu.append(item)
        other=Gtk.MenuItem(label="当前配色");other.get_style_context().add_class("kw-choice-current");menu.append(other)
        popup=menu.get_toplevel()
        self.assertEqual(popup.get_name(),"kw-vis-menu-window")
        def hx(c):return "#"+"".join(f"{round(v*255):02x}" for v in (c.red,c.green,c.blue))
        try:
            for panel in ("light","dark"):
                t=interface_theme("inferno",panel)
                p.load_from_data(native_editor_css("inferno",panel)+native_menu_css("inferno",panel))
                for w in (dialog,row,entry,send,popup,menu,item,other):w.get_style_context().invalidate()
                while Gtk.events_pending():Gtk.main_iteration_do(False)
                for w,want in ((dialog,t["surface"]),(row,t["surface"]),(entry,t["surface"]),(send,t["selected"]),(popup,t["surface"]),(menu,t["surface"]),(item,t["surface"]),(other,t["selected"])):
                    c=w.get_style_context().get_background_color(Gtk.StateFlags.NORMAL)
                    self.assertEqual(hx(c),want);self.assertAlmostEqual(c.alpha,1,places=3)
                self.assertEqual(hx(send.get_child().get_style_context().get_color(Gtk.StateFlags.NORMAL)),t["accent"])
                for state,widget,paper in ((Gtk.StateFlags.PRELIGHT,item,"hover"),(Gtk.StateFlags.BACKDROP,item,"surface"),(Gtk.StateFlags.INSENSITIVE,send,"disabledFill")):
                    self.assertEqual(hx(widget.get_style_context().get_background_color(state)),t[paper])
                self.assertEqual(hx(other.get_child().get_style_context().get_color(Gtk.StateFlags.NORMAL)),t["accent"])
                self.assertEqual(hx(entry.get_style_context().get_color(Gtk.StateFlags.NORMAL)),t["ink"])
        finally:
            menu.destroy();dialog.destroy();Gtk.StyleContext.remove_provider_for_screen(screen,p)

    def test_rounded_mask_corners_body_and_small_surfaces(self):
        def contains(rects,x,y):
            return any(l<=x<l+w and t<=y<t+h for l,t,w,h in rects)
        for w,h,r in ((280,36,18),(91,89,16),(129,150,24),(10,9,24),(501,257,24)):
            mask=rounded_rects(w,h,r)
            for x,y in ((0,0),(w-1,0),(0,h-1),(w-1,h-1)):
                self.assertFalse(contains(mask,x,y))
            for x,y in ((w//2,0),(0,h//2),(w-1,h//2),(w//2,h-1),(w//2,h//2)):
                self.assertTrue(contains(mask,x,y))
            for y in range(h):
                for x in range(min(r,w)):
                    self.assertEqual(contains(mask,x,y),contains(mask,w-1-x,h-1-y))
        self.assertTrue(contains(rounded_rects(1,1,18),0,0))

    def test_real_gtk_toplevel_shaped_before_first_map(self):
        try:
            import gi
            gi.require_version("Gtk","3.0")
            from gi.repository import Gtk
            if not Gtk.init_check(None)[0]:self.skipTest("No GTK display")
        except (ImportError,ValueError):self.skipTest("GTK unavailable")
        win=Gtk.Window();win.set_decorated(False);win.set_default_size(280,36)
        try:
            round_native_surface(win,"compactInput")
            win.realize()
            surf=win.get_window()
            if not surf.get_display().supports_shapes():self.skipTest("Display lacks native shape support")
            self.assertFalse(win.get_mapped())
            import ctypes as C
            from desktop.native.x11_pet_shape import Rect,bind
            from gi.repository import GdkX11
            if not isinstance(surf,GdkX11.X11Window):self.skipTest("Not an X11 window")
            lib=C.CDLL("libX11.so.6");ext=C.CDLL("libXext.so.6");ptr=C.c_void_p;pi=C.POINTER(C.c_int)
            disp=bind(lib,"XOpenDisplay",ptr,[C.c_char_p])(surf.get_display().get_name().encode())
            self.assertTrue(disp)
            read=bind(ext,"XShapeGetRectangles",C.POINTER(Rect),[ptr,C.c_ulong,C.c_int,pi,pi])
            free=bind(lib,"XFree",C.c_int,[ptr]);close=bind(lib,"XCloseDisplay",C.c_int,[ptr])
            try:
                scale=surf.get_scale_factor();w=surf.get_width()*scale;h=surf.get_height()*scale
                for kind in (0,2):  # real server-side bounding & input, not CSS / is_shaped()
                    n=C.c_int();order=C.c_int();buf=read(disp,surf.get_xid(),kind,C.byref(n),C.byref(order))
                    try:rects=[(v.x,v.y,v.w,v.h) for v in buf[:n.value]]
                    finally:free(buf)
                    def contains(x,y):return any(l<=x<l+sw and t<=y<t+sh for l,t,sw,sh in rects)
                    for x,y in ((0,0),(w-1,0),(0,h-1),(w-1,h-1)):self.assertFalse(contains(x,y))
                    for x,y in ((w//2,0),(0,h//2),(w//2,h//2)):self.assertTrue(contains(x,y))
            finally:close(disp)
        finally:win.destroy()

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
                    for glyph,paper,ink in (("off","control","ink"),("on","primary","primaryInk"),("pending","disabledFill","disabledInk"),("unknown","disabledFill","disabledInk")):
                        for cls in ("kw-off","kw-on","kw-pending","kw-unknown"):cs.remove_class(cls)
                        cs.add_class("kw-"+glyph);cs.invalidate()
                        while Gtk.events_pending():Gtk.main_iteration_do(False)
                        c=cs.get_background_color(Gtk.StateFlags.NORMAL)
                        self.assertEqual(hx(c),t[paper]);self.assertAlmostEqual(c.alpha,1,places=3)
                        self.assertEqual(hx(cs.get_color(Gtk.StateFlags.NORMAL)),t[ink])
        finally:win.destroy();Gtk.StyleContext.remove_provider_for_screen(screen,p)
