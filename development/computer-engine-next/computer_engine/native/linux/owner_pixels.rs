//! One fixed native owner light-frame profile. Optional local ROI is derived
//! from the same already scoped/masked RGB canvas, never from a low JPEG.
use crate::pixels::{Canvas,JPEG_QUALITY};
use freefall_client_core::backend::{CaptureDetailRequest,CaptureDetailImage,MAX_DETAIL_WIDTH,MAX_DETAIL_BYTES};

pub const OWNER_LIGHT_WIDTH:u32=1280;
pub const OWNER_DETAIL_QUALITY:u8=85;

#[derive(Debug,Clone,Copy,PartialEq,Eq)]
pub enum OwnerFrameProfile{Light,FullDetail}
impl OwnerFrameProfile{
    pub fn cap(self)->u32{match self{Self::Light=>OWNER_LIGHT_WIDTH,Self::FullDetail=>MAX_DETAIL_WIDTH}}
}
/// Owned by one actual Capture backend and never changed after construction.
/// No raw full-screen buffer is retained, requested ROI is one-shot.
pub struct OwnerEncoding{
    profile:OwnerFrameProfile,
    pending:Option<CaptureDetailRequest>,
    ready:Option<CaptureDetailImage>,
}
impl OwnerEncoding{
    pub fn new(profile:OwnerFrameProfile)->Self{Self{profile,pending:None,ready:None}}
    pub fn arm(&mut self,r:CaptureDetailRequest)->bool{
        if !r.valid()||self.pending.is_some()||self.ready.is_some(){return false}
        self.pending=Some(r);true
    }
    pub fn retire(&mut self){self.pending=None;self.ready=None;}
    pub fn take(&mut self)->Option<CaptureDetailImage>{self.ready.take()}
    /// Main canvas uses the same original integer box scaler/JPEG quality.
    /// On an explicit valid ROI only, read its pixels before main downscale.
    pub fn fit(&mut self,canvas:Canvas,region:[f64;4])->Canvas{
        self.ready=None;
        if let Some(req)=self.pending.take().filter(|r|r.expected_region==region) {
            self.ready=detail(&canvas,req);
        }
        canvas.fit_width(self.profile.cap())
    }
    pub fn jpeg_quality(&self)->u8{JPEG_QUALITY}
}
fn raw_rect(src:[u32;2],r:CaptureDetailRequest)->Option<[u32;4]>{r.raw_rect(src)}
fn crop_rgb(c:&Canvas,r:[u32;4])->Option<Canvas>{
    let [x,y,w,h]=r;
    if w==0||h==0||x.checked_add(w)?>c.width||y.checked_add(h)?>c.height{return None}
    let width=c.width as usize;
    let count=(w as usize).checked_mul(h as usize)?.checked_mul(3)?;
    let mut rgb=Vec::with_capacity(count);
    for iy in y..y+h{
        let start=(iy as usize).checked_mul(width)?.checked_add(x as usize)?.checked_mul(3)?;
        let end=start.checked_add(w as usize*3)?;
        rgb.extend_from_slice(c.rgb.get(start..end)?);
    }
    Some(Canvas{width:w,height:h,rgb})
}
fn detail(c:&Canvas,r:CaptureDetailRequest)->Option<CaptureDetailImage>{
    let source_size=[c.width,c.height];let rect=raw_rect(source_size,r)?;
    let roi=crop_rgb(c,rect)?.fit_width(MAX_DETAIL_WIDTH);
    if roi.width==0||roi.height==0{return None}
    let jpeg=roi.jpeg(OWNER_DETAIL_QUALITY).ok()?;
    if jpeg.is_empty()||jpeg.len()>MAX_DETAIL_BYTES{return None}
    Some(CaptureDetailImage{request:r,source_size,raw_rect:rect,
        size:[roi.width,roi.height],jpeg})
}
#[cfg(test)]
mod tests{
    use super::*;
    const REGION:[f64;4]=[10.,20.,1920.,1080.];
    fn request(rect:[u32;4])->CaptureDetailRequest{CaptureDetailRequest{
        from_seq:6,expected_region:REGION,frame_size:[960,540],rect,
    }}
    #[test]
    fn fixed_owner_light_does_not_change_legacy_or_default_encode_quality(){
        assert_eq!(crate::pixels::MAX_FRAME_WIDTH,1920);
        let mut p=OwnerEncoding::new(OwnerFrameProfile::Light);
        let main=p.fit(Canvas::black(1920,1080),REGION);
        assert_eq!((main.width,main.height),(960,540));assert_eq!(p.jpeg_quality(),70);
        assert!(p.take().is_none());
        // Profile is per original backend, not a changing process global.
        let mut full=OwnerEncoding::new(OwnerFrameProfile::FullDetail);
        let main=full.fit(Canvas::black(1920,1080),REGION);
        assert_eq!((main.width,main.height),(1920,1080));assert!(full.take().is_none());
    }
    #[test]
    fn one_requested_roi_before_downscale_does_not_change_main_geometry(){
        let mut p=OwnerEncoding::new(OwnerFrameProfile::Light);
        let r=request([100,120,150,90]);assert!(p.arm(r));assert!(!p.arm(r));
        let full=Canvas::black(1920,1080);
        let main=p.fit(full,REGION);assert_eq!((main.width,main.height),(960,540));
        let roi=p.take().unwrap();
        assert_eq!(roi.request,r);assert_eq!(roi.source_size,[1920,1080]);
        assert_eq!(roi.raw_rect,[200,240,300,180]);assert_eq!(roi.size,[300,180]);
        assert!(roi.jpeg.starts_with(&[0xff,0xd8]));assert!(roi.valid_for(r));
        assert!(p.take().is_none());
        let again=p.fit(Canvas::black(1920,1080),REGION);assert_eq!((again.width,again.height),(960,540));assert!(p.take().is_none());
    }
    #[test]
    fn geometry_change_large_roi_and_stop_retire_without_extra_encoding(){
        let mut p=OwnerEncoding::new(OwnerFrameProfile::Light);
        assert!(!p.arm(request([955,0,10,2])));
        assert!(p.arm(request([0,0,960,540])));
        p.fit(Canvas::black(1920,1080),REGION);assert!(p.take().is_none());
        assert!(p.arm(request([50,50,100,100])));
        p.fit(Canvas::black(1920,1080),[11.,20.,1920.,1080.]);assert!(p.take().is_none());
        assert!(p.arm(request([50,50,100,100])));p.retire();
        p.fit(Canvas::black(1920,1080),REGION);assert!(p.take().is_none());
    }
    #[test]
    fn detail_crop_uses_actual_already_masked_pixels_and_never_upsamples(){
        let mut c=Canvas{width:8,height:8,rgb:vec![255;8*8*3]};
        let region=[0.,0.,8.,8.];
        freefall_client_core::privacy::black_out(&mut c.rgb,c.width,c.height,3,region,&[[2.,2.,2.,2.]]);
        let q=CaptureDetailRequest{from_seq:1,expected_region:region,frame_size:[4,4],rect:[1,1,1,1]};
        let rect=raw_rect([8,8],q).unwrap();
        assert_eq!(rect,[2,2,2,2]);let crop=crop_rgb(&c,rect).unwrap();
        assert_eq!(crop.rgb,vec![0;2*2*3]);assert_eq!(detail(&c,q).unwrap().size,[2,2]);
    }
}
