//! Existing Windows registered protocol and actual Explorer folder open.
//! No program paths/commands, no network shares/devices, no extra screenshot.
use super::{WindowsApps,Application,RegisteredApps,Window,evidence,canonical_image,wide,shell_string};
use crate::application::targets::{AuxiliaryTarget,AuxiliaryOutcome,FolderSpec,KnownFolder,is_local_drive_path};
use freefall_windows::win::probe;
use std::{ffi::{OsStr,OsString},os::windows::{ffi::OsStringExt,fs::MetadataExt},path::{Path,PathBuf,Component},fs,mem::ManuallyDrop,time::{Duration,Instant}};
use windows::core::{Interface,PCWSTR,PWSTR,GUID,w};
use windows::Win32::System::Com::{CoCreateInstance,CoTaskMemFree,CLSCTX_INPROC_SERVER,IBindCtx};
use windows::Win32::System::Variant::{VARIANT,VARIANT_0,VARIANT_0_0,VARIANT_0_0_0,VT_I4};
use windows::Win32::Storage::FileSystem::GetDriveTypeW;
use windows::Win32::UI::WindowsAndMessaging::SW_SHOWNORMAL;
use windows::Win32::UI::Shell::{AssocQueryStringW,ASSOCF_IS_PROTOCOL,ASSOCSTR_EXECUTABLE,ASSOCSTR_APPID,ASSOCSTR,SHGetKnownFolderPath,KNOWN_FOLDER_FLAG,FOLDERID_Profile,FOLDERID_Desktop,FOLDERID_Documents,FOLDERID_Downloads,FOLDERID_Pictures,FOLDERID_Music,FOLDERID_Videos,FOLDERID_Public,FOLDERID_ProgramFiles,FOLDERID_Windows,ShellExecuteW,SHParseDisplayName,SHOpenFolderAndSelectItems,ShellWindows,IShellWindows,IWebBrowser2,PathCreateFromUrlW};
fn known_path(id:&GUID)->Option<PathBuf>{unsafe{SHGetKnownFolderPath(id,KNOWN_FOLDER_FLAG(0),None)}.ok().and_then(shell_string).map(PathBuf::from)}
fn known_id(k:KnownFolder)->&'static GUID{match k{KnownFolder::Home=>&FOLDERID_Profile,KnownFolder::Desktop=>&FOLDERID_Desktop,KnownFolder::Documents=>&FOLDERID_Documents,KnownFolder::Downloads=>&FOLDERID_Downloads,KnownFolder::Pictures=>&FOLDERID_Pictures,KnownFolder::Music=>&FOLDERID_Music,KnownFolder::Videos=>&FOLDERID_Videos,KnownFolder::Public=>&FOLDERID_Public,KnownFolder::Applications=>&FOLDERID_ProgramFiles}}
/// Trusted OS normalization only. The explicit user input cannot use device
/// or UNC prefixes. Strip an OS-returned extended prefix only for DOS paths.
fn os_dos(path:PathBuf)->Option<PathBuf>{
 let text=path.to_str()?;let plain=text.strip_prefix(r"\\?\").unwrap_or(text);is_local_drive_path(plain).then(||PathBuf::from(plain))
}
fn lexical(path:&Path)->Option<PathBuf>{
 let mut parts=path.components();let prefix=parts.next()?;let root=parts.next()?;if !matches!(prefix,Component::Prefix(_))||root!=Component::RootDir{return None}
 let mut out=PathBuf::from(prefix.as_os_str());out.push(root.as_os_str());
 for c in parts{match c{Component::CurDir=>{},Component::ParentDir=>{if out.components().count()<=2||!out.pop(){return None}},Component::Normal(n)=>out.push(n),_=>return None}}
 os_dos(out)
}
fn local_drive(path:&Path)->bool{
 let Some(text)=path.to_str()else{return false};if !is_local_drive_path(text){return false}
 let root=wide(OsStr::new(&format!("{}:\\",&text[..1])));
 // DRIVE_REMOVABLE, DRIVE_FIXED, DRIVE_CDROM, DRIVE_RAMDISK; never
 // DRIVE_REMOTE or unknown/nonexistent. No UNC/device names ever queried.
 matches!(unsafe{GetDriveTypeW(PCWSTR(root.as_ptr()))},2|3|5|6)
}
/// Follow only reparse links that can themselves be resolved on local DOS
/// volumes; refuse unknown reparse objects and network redirection before
/// traversing them. All components must be real directories.
fn local_folder(mut path:PathBuf)->Option<PathBuf>{
 'resolve:for _ in 0..16{
  path=lexical(&os_dos(path)?)?;if !local_drive(&path){return None}
  let parts=path.components().map(|p|p.as_os_str().to_os_string()).collect::<Vec<_>>();if parts.len()<2{return None}
  let mut current=PathBuf::from(&parts[0]);current.push(&parts[1]);
  for (i,part) in parts.iter().enumerate().skip(2){
   current.push(part);let meta=fs::symlink_metadata(&current).ok()?;
   if meta.file_attributes()&0x400!=0{
    let target=fs::read_link(&current).ok()?;let mut resolved=if target.is_absolute(){os_dos(target)?}else{if target.has_root(){return None}current.parent()?.join(target)};
    for tail in &parts[i+1..]{resolved.push(tail)}
    path=resolved;continue 'resolve
   }
   if !meta.is_dir(){return None}
  }
  if !current.is_dir(){return None}
  let final_path=os_dos(current.canonicalize().ok()?)?;if !local_drive(&final_path)||!final_path.is_dir(){return None}
  return Some(final_path)
 }None
}
fn resolve_folder(spec:&FolderSpec)->Option<PathBuf>{let path=match spec{FolderSpec::Known(k)=>known_path(known_id(*k))?,FolderSpec::HomeRelative(r)=>known_path(&FOLDERID_Profile)?.join(r),FolderSpec::LocalAbsolute(p)=>PathBuf::from(p)};local_folder(path)}
fn same_path(a:&Path,b:&Path)->bool{a.as_os_str().to_string_lossy().replace('/',"\\").trim_end_matches('\\').eq_ignore_ascii_case(b.as_os_str().to_string_lossy().replace('/',"\\").trim_end_matches('\\'))}
fn folder_url(url:&str)->Option<PathBuf>{
 if !url.to_ascii_lowercase().starts_with("file:///"){return None}
 let src=wide(OsStr::new(url));let mut out=vec![0u16;32768];let mut n=out.len() as u32;
 unsafe{PathCreateFromUrlW(PCWSTR(src.as_ptr()),PWSTR(out.as_mut_ptr()),&mut n,0)}.ok()?;
 let e=out.iter().position(|u|*u==0)?;lexical(&PathBuf::from(OsString::from_wide(&out[..e])))
}
fn explorer()->Option<Application>{let p=known_path(&FOLDERID_Windows)?.join("explorer.exe");let image=canonical_image(&p)?;Some(Application::Executable{registered:p,image,display:"File Explorer".into()})}
/// Read only exact requested folder locations from genuine Explorer windows,
/// never report whatever other window happened to be frontmost.
fn folder_windows(path:&Path,app:&Application)->Vec<Window>{
 let Ok(shell):Result<IShellWindows,_>=(unsafe{CoCreateInstance(&ShellWindows,None,CLSCTX_INPROC_SERVER)})else{return vec![]};
 let Ok(count)=(unsafe{shell.Count()})else{return vec![]};let mut result=vec![];
 for i in 0..count.clamp(0,4096){
  let idx=VARIANT{Anonymous:VARIANT_0{Anonymous:ManuallyDrop::new(VARIANT_0_0{vt:VT_I4,Anonymous:VARIANT_0_0_0{lVal:i},..Default::default()})}};
  let Ok(d)=(unsafe{shell.Item(&idx)})else{continue};let Ok(web)=d.cast::<IWebBrowser2>()else{continue};
  let Ok(raw)=(unsafe{web.HWND()})else{continue};let h=probe::hwnd(raw.0);let Some(w)=evidence(h)else{continue};
  if !app.matches(w.pid){continue}
  let Ok(url)=(unsafe{web.LocationURL()})else{continue};let Some(actual)=folder_url(&url.to_string())else{continue};
  if same_path(&actual,path)&&!result.contains(&w){result.push(w)}
 }result
}
fn association(scheme:&str,kind:ASSOCSTR)->Option<String>{
 let src=wide(OsStr::new(scheme));let mut len=0u32;
 let _=unsafe{AssocQueryStringW(ASSOCF_IS_PROTOCOL,kind,PCWSTR(src.as_ptr()),w!("open"),None,&mut len)};
 if len==0||len>32768{return None}let mut out=vec![0u16;len as usize];
 let result=unsafe{AssocQueryStringW(ASSOCF_IS_PROTOCOL,kind,PCWSTR(src.as_ptr()),w!("open"),Some(PWSTR(out.as_mut_ptr())),&mut len)};result.ok().ok()?;
 let n=out.iter().position(|v|*v==0)?;let value=String::from_utf16(&out[..n]).ok()?;(!value.is_empty()).then_some(value)
}
fn link_handler(scheme:&str)->Option<String>{
 if let Some(path)=association(scheme,ASSOCSTR_EXECUTABLE).and_then(|p|canonical_image(Path::new(&p))){return Some(path.to_string_lossy().into_owned())}
 association(scheme,ASSOCSTR_APPID)
}
fn open_link(url:&str,scheme:&str,stop:&dyn Fn()->bool)->AuxiliaryOutcome{
 if stop(){return AuxiliaryOutcome::Cancelled}
 let Some(registered)=link_handler(scheme)else{return AuxiliaryOutcome::Unavailable};
 if stop(){return AuxiliaryOutcome::Cancelled}
 // Recheck real registered OS association immediately before the one open.
 if link_handler(scheme).as_ref()!=Some(&registered){return AuxiliaryOutcome::Unavailable}
 let target=wide(OsStr::new(url));if stop(){return AuxiliaryOutcome::Cancelled}
 let handle=unsafe{ShellExecuteW(None,w!("open"),PCWSTR(target.as_ptr()),PCWSTR::null(),PCWSTR::null(),SW_SHOWNORMAL)};
 // Shell submission does not establish that the browser loaded the URL or
 // the mail program presented a draft. Never send mail or read browser tabs.
 if handle.0 as isize>32{AuxiliaryOutcome::Submitted}else{AuxiliaryOutcome::Refused}
}
struct Pidl(*mut windows::Win32::UI::Shell::Common::ITEMIDLIST);
impl Drop for Pidl{fn drop(&mut self){unsafe{CoTaskMemFree(Some(self.0.cast()))}}}
fn submit_folder(path:&Path,stop:&dyn Fn()->bool)->AuxiliaryOutcome{
 if stop(){return AuxiliaryOutcome::Cancelled}
 // Resolve only an already-proven plain directory through the Shell's PIDL,
 // not a file association or arbitrary executable command line.
 let Some(actual)=local_folder(path.to_path_buf())else{return AuxiliaryOutcome::Unavailable};
 if !same_path(path,&actual){return AuxiliaryOutcome::Unavailable}
 let mut raw=std::ptr::null_mut();let w=wide(actual.as_os_str());let mut attrs=0u32;
 if unsafe{SHParseDisplayName(PCWSTR(w.as_ptr()),None::<&IBindCtx>,&mut raw,0x60000000,Some(&mut attrs))}.is_err()||raw.is_null(){return AuxiliaryOutcome::Unavailable}
 let pidl=Pidl(raw);if attrs&0x60000000!=0x60000000{return AuxiliaryOutcome::Unavailable}
 if stop(){return AuxiliaryOutcome::Cancelled}
 if unsafe{SHOpenFolderAndSelectItems(pidl.0,None,0)}.is_ok(){AuxiliaryOutcome::Submitted}else{AuxiliaryOutcome::Refused}
}
fn open_folder(apps:&mut WindowsApps,spec:&FolderSpec,activate:bool,stop:&dyn Fn()->bool)->AuxiliaryOutcome{
 if stop(){return AuxiliaryOutcome::Cancelled}
 let Some(path)=resolve_folder(spec)else{return AuxiliaryOutcome::Unavailable};let Some(app)=explorer()else{return AuxiliaryOutcome::Unavailable};
 let current=folder_windows(&path,&app);let foreground=apps.foreground();
 if current.iter().any(|w|foreground.as_ref()==Some(w)){return AuxiliaryOutcome::Observed{foreground:true}}
 if let Some(w)=current.first(){
  if !activate{return AuxiliaryOutcome::Observed{foreground:false}}
  if stop(){return AuxiliaryOutcome::Cancelled}
  if !apps.activate_interruptible(&app,w,stop){return if stop(){AuxiliaryOutcome::Cancelled}else{AuxiliaryOutcome::Observed{foreground:false}}}
 }else{
  let result=submit_folder(&path,stop);if result!=AuxiliaryOutcome::Submitted{return result}
 }
 let due=Instant::now()+Duration::from_secs(4);let mut observed=false;
 loop{if stop(){return AuxiliaryOutcome::Submitted}
  let windows=folder_windows(&path,&app);observed|=!windows.is_empty();
  if windows.iter().any(|w|apps.foreground().as_ref()==Some(w)){return AuxiliaryOutcome::Observed{foreground:true}}
  if observed&&!activate{return AuxiliaryOutcome::Observed{foreground:false}}
  if Instant::now()>=due{return if observed{AuxiliaryOutcome::Observed{foreground:false}}else{AuxiliaryOutcome::Submitted}}
  std::thread::sleep(Duration::from_millis(80));
 }
}
pub fn open(apps:&mut WindowsApps,target:&AuxiliaryTarget,activate:bool,stop:&dyn Fn()->bool)->AuxiliaryOutcome{match target{
 AuxiliaryTarget::Link{url,scheme}=>open_link(url,scheme,stop),
 AuxiliaryTarget::Folder(spec)=>open_folder(apps,spec,activate,stop)
}}
