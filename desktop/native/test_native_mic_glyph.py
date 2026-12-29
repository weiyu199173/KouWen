"""Real GTK SVG decode and original mic allocation; no physical device."""
import unittest
from desktop.native.native_mic_control import NativeMicButton,MicView,mic_glyph_pixbuf
from desktop.native.vis_theme import interface_theme,native_mic_css,gtk_priority

def rgb(value):return tuple(int(value[i:i+2],16) for i in (1,3,5))
def contrast(a,b):
    def lum(color):
        raw=[v/255 for v in rgb(color)]
        return sum(w*(v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4) for w,v in zip((.2126,.7152,.0722),raw))
    x,y=sorted((lum(a),lum(b)));return (y+.05)/(x+.05)

class NativeMicGlyphTests(unittest.TestCase):
    def test_vector_pixels_without_cairo_and_real_original_slot_all_eight_themes(self):
        try:
            import gi
            gi.require_version("Gtk","3.0");gi.require_version("GdkPixbuf","2.0")
            from gi.repository import Gtk,Gdk,GdkPixbuf
            if not Gtk.init_check(None)[0]:self.skipTest("GTK display unavailable")
        except (ImportError,ValueError):self.skipTest("GTK unavailable")
        provider=Gtk.CssProvider();screen=Gdk.Screen.get_default()
        Gtk.StyleContext.add_provider_for_screen(screen,provider,gtk_priority(Gtk))
        window=Gtk.OffscreenWindow();overlay=Gtk.Overlay();view=Gtk.DrawingArea()
        view.set_size_request(388,540);overlay.add(view);window.add(overlay)
        state=[MicView(1,0,"off",False,"enable","off")]
        forbidden=lambda: self.fail("no physical microphone or grant actions permitted")
        mic=NativeMicButton(Gtk,Gdk,window,view,overlay,{"enable":forbidden,"mute":forbidden},
          lambda:state[0],lambda:True,lambda *_:False)
        rev=1;window.set_default_size(388,540);window.show_all()
        try:
            for orb in ("black","white","silver","inferno"):
                for panel in ("light","dark"):
                    with self.subTest(orb=orb,panel=panel):
                        t=interface_theme(orb,panel);provider.load_from_data(native_mic_css(orb,panel))
                        fingerprints=[]
                        for stage,active,action,paper,ink in (
                            ("off",False,"enable","control","ink"),("listening",True,"mute","primary","primaryInk"),
                            ("reviewing",False,None,"disabledFill","disabledInk"),
                            ("release_unknown",False,None,"disabledFill","disabledInk")):
                            rev+=1;state[0]=MicView(rev,1,stage,active,action,stage)
                            mic.update_layout(1,(210.,453.,238.,479.,13.),True)
                            while Gtk.events_pending():Gtk.main_iteration_do(False)
                            mic.refresh()
                            while Gtk.events_pending():Gtk.main_iteration_do(False)
                            self.assertTrue(mic._allocated())
                            self.assertEqual((mic.button.get_allocated_width(),mic.button.get_allocated_height()),(28,26))
                            self.assertEqual(mic._icon_key,(state[0].glyph,t[ink],t[paper],18))
                            p=mic.icon.get_pixbuf();self.assertIsNotNone(p)
                            self.assertEqual((p.get_width(),p.get_height()),(18,18))
                            self.assertTrue(p.get_has_alpha())
                            pixels=p.get_pixels();stride=p.get_rowstride();channels=p.get_n_channels()
                            mask=[pixels[y*stride+x*channels:y*stride+x*channels+4] for y in range(18) for x in range(18)]
                            # Verify actual rendered vector ink exists, not a
                            # blank pixbuf/Cairo failure or CSS-only assertion.
                            self.assertGreater(sum(px[3]>240 and tuple(px[:3])==rgb(t[ink]) for px in mask),8)
                            self.assertGreater(sum(px[3]>100 for px in mask),30)
                            self.assertGreater(sum(px[3]==0 for px in mask),50)
                            self.assertGreaterEqual(contrast(t[paper],t[ink]),4.5)
                            fingerprints.append(bytes(pixels))
                        self.assertEqual(len(set(fingerprints)),4)
            # All glyph states also decode in a legacy larger original slot.
            for glyph in ("off","on","pending","unknown"):
                p=mic_glyph_pixbuf(GdkPixbuf,glyph,"#29262b","#ffffff",22)
                self.assertEqual((p.get_width(),p.get_height()),(22,22))
        finally:
            mic.close();mic.close()
            self.assertFalse(mic.refresh());self.assertIsNone(mic.slot)
            self.assertIsNone(mic.icon.get_pixbuf())
            window.destroy();mic.close()
            Gtk.StyleContext.remove_provider_for_screen(screen,provider)
