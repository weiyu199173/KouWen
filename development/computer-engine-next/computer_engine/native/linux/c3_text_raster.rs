//! Optional Pango/Cairo in-process plain Unicode raster. No markup, file
//! rendering, external process, clipboard, links, or input. If libraries or
//! glyph coverage are missing, do not advertise/render text.
use std::{ffi::{c_char,c_int,c_void,CString},ptr,sync::{Mutex,OnceLock}};
type P=*mut c_void;
#[derive(Clone,Copy,Default)]#[repr(C)]struct BoxRect{x:c_int,y:c_int,width:c_int,height:c_int}
pub struct TextRaster{pub width:u16,pub height:u16,pub bits:Vec<bool>}
pub struct TextApi{
    _process_library:usize,
    raster_lock:Mutex<()>,
    surface:unsafe extern "C" fn(c_int,c_int,c_int)->P,
    surface_status:unsafe extern "C" fn(P)->c_int,
    surface_destroy:unsafe extern "C" fn(P),
    context:unsafe extern "C" fn(P)->P,
    context_status:unsafe extern "C" fn(P)->c_int,
    context_destroy:unsafe extern "C" fn(P),
    layout:unsafe extern "C" fn(P)->P,
    set_text:unsafe extern "C" fn(P,*const c_char,c_int),
    font:unsafe extern "C" fn(*const c_char)->P,
    set_font:unsafe extern "C" fn(P,P),
    free_font:unsafe extern "C" fn(P),
    unknown_glyphs:unsafe extern "C" fn(P)->c_int,
    extents:unsafe extern "C" fn(P,*mut BoxRect,*mut BoxRect),
    unref:unsafe extern "C" fn(P),
    move_to:unsafe extern "C" fn(P,f64,f64),
    source:unsafe extern "C" fn(P,f64,f64,f64,f64),
    show:unsafe extern "C" fn(P,P),
    surface_flush:unsafe extern "C" fn(P),
    data:unsafe extern "C" fn(P)->*mut u8,
    stride:unsafe extern "C" fn(P)->c_int,
}
impl TextApi{
    pub fn open()->Option<&'static Self>{
        // Pango/fontconfig may cache fonts on background threads. It is
        // unsafe to dlclose the code while those workers are still alive.
        // One fixed library handle for this owner process, never per stroke
        // or session; OS reclaims it at process exit.
        static API:OnceLock<Option<TextApi>>=OnceLock::new();
        API.get_or_init(Self::load).as_ref()
    }
    fn load()->Option<Self>{
        unsafe{
            let lib=libc::dlopen(c"libpangocairo-1.0.so.0".as_ptr(),libc::RTLD_NOW|libc::RTLD_LOCAL|libc::RTLD_NODELETE);
            if lib.is_null(){return None}
            fn sym<T:Copy>(lib:P,name:&[u8])->Option<T>{
                // Only static, NUL-terminated symbol names and exact C ABI
                // signatures below. Never user/model-selected libraries.
                let p=unsafe{libc::dlsym(lib,name.as_ptr().cast())};
                if p.is_null()||std::mem::size_of::<T>()!=std::mem::size_of::<P>(){return None}
                Some(unsafe{std::mem::transmute_copy::<P,T>(&p)})
            }
            let build=||Some(Self{
                _process_library:lib as usize,raster_lock:Mutex::new(()),surface:sym(lib,b"cairo_image_surface_create\0")?,
                surface_status:sym(lib,b"cairo_surface_status\0")?,surface_destroy:sym(lib,b"cairo_surface_destroy\0")?,
                context:sym(lib,b"cairo_create\0")?,context_status:sym(lib,b"cairo_status\0")?,context_destroy:sym(lib,b"cairo_destroy\0")?,
                layout:sym(lib,b"pango_cairo_create_layout\0")?,set_text:sym(lib,b"pango_layout_set_text\0")?,
                font:sym(lib,b"pango_font_description_from_string\0")?,set_font:sym(lib,b"pango_layout_set_font_description\0")?,
                free_font:sym(lib,b"pango_font_description_free\0")?,unknown_glyphs:sym(lib,b"pango_layout_get_unknown_glyphs_count\0")?,
                extents:sym(lib,b"pango_layout_get_pixel_extents\0")?,unref:sym(lib,b"g_object_unref\0")?,
                move_to:sym(lib,b"cairo_move_to\0")?,source:sym(lib,b"cairo_set_source_rgba\0")?,
                show:sym(lib,b"pango_cairo_show_layout\0")?,surface_flush:sym(lib,b"cairo_surface_flush\0")?,
                data:sym(lib,b"cairo_image_surface_get_data\0")?,stride:sym(lib,b"cairo_image_surface_get_stride\0")?,
            });
            if let Some(api)=build(){Some(api)}else{libc::dlclose(lib);None}
        }
    }
    pub fn raster(&self,t:&str)->Option<TextRaster>{self.sized(t,13)}
    pub fn sized(&self,t:&str,size:u8)->Option<TextRaster>{
        let description=match size{13=>c"Sans 13",18=>c"Sans 18",24=>c"Sans 24",_=>return None};
        if t.is_empty()||t.chars().count()>120||t.len()>480||t.chars().any(char::is_control){return None}
        let _serial=self.raster_lock.lock().ok()?;
        let t=CString::new(t).ok()?;
        unsafe{
            let scratch=(self.surface)(2,1,1); // Cairo A8: alpha-only, zero initial contents
            if scratch.is_null(){return None}
            let cr=(self.context)(scratch);
            if cr.is_null(){(self.surface_destroy)(scratch);return None}
            let l=(self.layout)(cr);
            let font=(self.font)(description.as_ptr());
            let mut result=None;
            if !l.is_null()&&!font.is_null()&&(self.surface_status)(scratch)==0&&(self.context_status)(cr)==0{
                (self.set_font)(l,font);(self.set_text)(l,t.as_ptr(),-1);
                let mut ink=BoxRect::default();(self.extents)(l,&mut ink,ptr::null_mut());
                let w=ink.width.checked_add(6);let h=ink.height.checked_add(6);
                if (self.unknown_glyphs)(l)==0&&w.is_some_and(|v|(7..=1024).contains(&v))
                     &&h.is_some_and(|v|(7..=128).contains(&v)){
                    let (w,h)=(w.unwrap(),h.unwrap());
                    let surf=(self.surface)(2,w,h);
                    if !surf.is_null(){
                        let out=(self.context)(surf);
                        if !out.is_null()&&(self.surface_status)(surf)==0&&(self.context_status)(out)==0{
                            (self.move_to)(out,3.-f64::from(ink.x),3.-f64::from(ink.y));
                            (self.source)(out,1.,1.,1.,1.);(self.show)(out,l);(self.surface_flush)(surf);
                            let stride=(self.stride)(surf);let p=(self.data)(surf);
                            if !p.is_null()&&stride>=w&&stride<=w+64&&(self.context_status)(out)==0&&(self.surface_status)(surf)==0{
                                let b=std::slice::from_raw_parts(p,(stride*h) as usize);
                                let bits=(0..h).flat_map(|y|(0..w).map(move|x|b[(y*stride+x) as usize]>64)).collect::<Vec<_>>();
                                if bits.iter().any(|x|*x){result=Some(TextRaster{width:w as u16,height:h as u16,bits});}
                            }
                        }
                        if !out.is_null(){(self.context_destroy)(out)}
                        (self.surface_destroy)(surf);
                    }
                }
            }
            if !font.is_null(){(self.free_font)(font)}
            if !l.is_null(){(self.unref)(l)}
            (self.context_destroy)(cr);(self.surface_destroy)(scratch);
            result
        }
    }
}
#[cfg(test)]mod tests{
    use super::*;
    #[test]fn actual_pango_plain_unicode_or_capability_absent(){
        if let Some(api)=TextApi::open(){
            let v=api.raster("x² + √2 = 3").expect("installed formula glyph coverage");
            assert!(v.width>20&&v.height>8&&v.bits.iter().any(|x|*x));
            assert!(v.bits.iter().any(|x|!*x));assert!(api.raster("line\n2").is_none());
        }
    }
}
