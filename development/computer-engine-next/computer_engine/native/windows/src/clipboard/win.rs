//! WIC validates the server's exact PNG in memory; Windows Clipboard receives
//! PNG and standard CF_DIB. No previous clipboard data is read and no file
//! or screen capture is created.
use super::{Picture,ClipboardReceipt};
use windows::core::w;
use windows::Win32::Foundation::{HWND,HANDLE,HGLOBAL,GlobalFree};
use windows::Win32::Graphics::Imaging::{CLSID_WICImagingFactory,IWICImagingFactory,IWICPalette,GUID_ContainerFormatPng,GUID_WICPixelFormat32bppBGRA,WICDecodeMetadataCacheOnDemand,WICBitmapDitherTypeNone,WICBitmapPaletteTypeCustom};
use windows::Win32::System::Com::{CoCreateInstance,CLSCTX_INPROC_SERVER};
use windows::Win32::System::DataExchange::{OpenClipboard,CloseClipboard,EmptyClipboard,SetClipboardData,RegisterClipboardFormatW,IsClipboardFormatAvailable};
use windows::Win32::System::Memory::{GlobalAlloc,GlobalLock,GlobalUnlock,GMEM_MOVEABLE};
use windows::Win32::System::Ole::CF_DIB;
use windows::Win32::UI::WindowsAndMessaging::{CreateWindowExW,DestroyWindow,WS_EX_TOOLWINDOW,WS_EX_NOACTIVATE,WS_POPUP};
fn failure()->String{"copy_failed: native picture validation or clipboard unavailable".into()}
fn dib(picture:&Picture)->Result<Vec<u8>,String>{
 let[w,h]=picture.size;let wi=i32::try_from(w).map_err(|_|failure())?;let hi=i32::try_from(h).map_err(|_|failure())?;
 let stride=w.checked_mul(4).ok_or_else(failure)?;let len=stride.checked_mul(h).ok_or_else(failure)?;
 let mut data=Vec::new();let total=40usize.checked_add(len as usize).ok_or_else(failure)?;data.try_reserve_exact(total).map_err(|_|failure())?;
 data.extend(40u32.to_le_bytes());data.extend(wi.to_le_bytes());data.extend((-hi).to_le_bytes());data.extend(1u16.to_le_bytes());data.extend(32u16.to_le_bytes());
 data.extend(0u32.to_le_bytes());data.extend(len.to_le_bytes());data.extend([0u8;16]);data.resize(total,0);
 // COM was initialized on the existing Windows owner thread.
 unsafe{
  let factory:IWICImagingFactory=CoCreateInstance(&CLSID_WICImagingFactory,None,CLSCTX_INPROC_SERVER).map_err(|_|failure())?;
  let stream=factory.CreateStream().map_err(|_|failure())?;stream.InitializeFromMemory(&picture.png).map_err(|_|failure())?;
  let decoder=factory.CreateDecoderFromStream(&stream,std::ptr::null(),WICDecodeMetadataCacheOnDemand).map_err(|_|failure())?;
  if decoder.GetContainerFormat().map_err(|_|failure())?!=GUID_ContainerFormatPng||decoder.GetFrameCount().map_err(|_|failure())?!=1{return Err(failure())}
  let frame=decoder.GetFrame(0).map_err(|_|failure())?;let(mut actual_w,mut actual_h)=(0,0);frame.GetSize(&mut actual_w,&mut actual_h).map_err(|_|failure())?;
  if [actual_w,actual_h]!=picture.size{return Err(failure())}
  let converter=factory.CreateFormatConverter().map_err(|_|failure())?;
  converter.Initialize(&frame,&GUID_WICPixelFormat32bppBGRA,WICBitmapDitherTypeNone,None::<&IWICPalette>,0.,WICBitmapPaletteTypeCustom).map_err(|_|failure())?;
  converter.CopyPixels(std::ptr::null(),stride,&mut data[40..]).map_err(|_|failure())?;
 }
 Ok(data)
}
struct Memory(Option<HGLOBAL>);
impl Memory{
 fn new(data:&[u8])->Result<Self,String>{
  let h=unsafe{GlobalAlloc(GMEM_MOVEABLE,data.len())}.map_err(|_|failure())?;let this=Self(Some(h));
  let p=unsafe{GlobalLock(h)};if p.is_null(){return Err(failure())}
  unsafe{std::ptr::copy_nonoverlapping(data.as_ptr(),p.cast(),data.len());let _=GlobalUnlock(h);}
  Ok(this)
 }
 fn transfer(&mut self,format:u32)->bool{let Some(h)=self.0 else{return false};
  if unsafe{SetClipboardData(format,Some(HANDLE(h.0)))}.is_ok(){self.0=None;true}else{false}
 }
}
impl Drop for Memory{fn drop(&mut self){if let Some(h)=self.0.take(){let _=unsafe{GlobalFree(Some(h))};}}}
struct ClipboardWindow(HWND);impl Drop for ClipboardWindow{fn drop(&mut self){let _=unsafe{DestroyWindow(self.0)};}}
struct ClipboardOpen;impl Drop for ClipboardOpen{fn drop(&mut self){let _=unsafe{CloseClipboard()};}}
pub fn write(picture:&Picture,stop:&dyn Fn()->bool)->Result<ClipboardReceipt,String>{
 if stop(){return Err("interrupted before native clipboard request".into())}
 // Prepare both data handles before replacing the clipboard; no damage if
 // image decoding/allocation or clipboard ownership fails.
 let bitmap=dib(picture)?;let mut image=Memory::new(&picture.png)?;let mut dib=Memory::new(&bitmap)?;
 let png_format=unsafe{RegisterClipboardFormatW(w!("PNG"))};if png_format==0{return Err(failure())}
 if stop(){return Err("interrupted before native clipboard request".into())}
 // Clipboard owner must be a real HWND; a hidden system STATIC window on
 // this owner thread is not another visual assistant or input backend.
 let hwnd=unsafe{CreateWindowExW(WS_EX_TOOLWINDOW|WS_EX_NOACTIVATE,w!("STATIC"),w!(""),WS_POPUP,0,0,1,1,None,None,None,None)}.map_err(|_|failure())?;
 let window=ClipboardWindow(hwnd);unsafe{OpenClipboard(Some(window.0))}.map_err(|_|failure())?;let _opened=ClipboardOpen;
 if stop(){return Err("interrupted before native clipboard request".into())}
 unsafe{EmptyClipboard()}.map_err(|_|failure())?;
 // Once emptying succeeds, finish the one already-started native commit.
 // Each successful SetClipboardData transfers ownership to Windows.
 let png=image.transfer(png_format);let dib=dib.transfer(u32::from(CF_DIB.0));
 let receipt=ClipboardReceipt{png:png&&unsafe{IsClipboardFormatAvailable(png_format)}.is_ok(),dib:dib&&unsafe{IsClipboardFormatAvailable(u32::from(CF_DIB.0))}.is_ok()};
 if !receipt.png&&!receipt.dib{return Err("copy_failed: native clipboard was emptied but picture write was not confirmed".into())}
 Ok(receipt)
}

#[cfg(test)]mod tests{
 use super::*;
 fn fixture()->Picture{Picture{png:super::super::decode("iVBORw0KGgoAAAANSUhEUgAAAAoAAAAICAIAAABPmPnhAAAAEUlEQVR4nGNQdsvEgxiGqzQAtmlBodJiK+QAAAAASUVORK5CYII=").unwrap(),size:[10,8]}}
 #[test]fn native_wic_fixture_decodes_pixels_without_touching_clipboard(){
  freefall_windows::win::init().unwrap();let image=dib(&fixture()).unwrap();assert_eq!(image.len(),40+10*8*4);assert_eq!(&image[..4],&40u32.to_le_bytes());assert_eq!(&image[40..44],&[105,70,35,255]);
 }
 /// This one actually replaces the current Clipboard with a synthetic test
 /// picture. Never run by default on CI or the user's real desktop.
 #[test]fn explicitly_authorized_test_clipboard_write(){
  if std::env::var("KOUWEN_WINDOWS_E2E_CLIPBOARD").as_deref()!=Ok("1"){return}
  freefall_windows::win::init().unwrap();let receipt=write(&fixture(),&||false).unwrap();assert!(receipt.png||receipt.dib);
 }
}
