use super::{RegisteredApps,Window};
use freefall_windows::win::probe;
use std::{ffi::{OsStr,OsString},fs,os::windows::ffi::{OsStrExt,OsStringExt},path::{Path,PathBuf},time::{Duration,Instant}};
use windows::core::{Interface,PCWSTR,PWSTR,w};
use windows::Win32::Foundation::{CloseHandle,HWND,HANDLE};
use windows::Win32::System::Com::{CoCreateInstance,CoTaskMemFree,IBindCtx,IPersistFile,CLSCTX_INPROC_SERVER,STGM_READ};
use windows::Win32::System::Registry::{HKEY,HKEY_CURRENT_USER,HKEY_LOCAL_MACHINE,RRF_RT_REG_SZ,RegGetValueW};
use windows::Win32::System::Threading::{OpenProcess,PROCESS_QUERY_LIMITED_INFORMATION};
use windows::Win32::Storage::Packaging::Appx::GetApplicationUserModelId;
use windows::Win32::UI::WindowsAndMessaging::{GetForegroundWindow,IsIconic,SetForegroundWindow,ShowWindowAsync,SW_RESTORE,SW_SHOWNORMAL};
use windows::Win32::UI::Shell::{ShellExecuteW,ShellLink,IShellLinkW,SHGetKnownFolderPath,SHGetKnownFolderItem,IShellItem,IShellItem2,IEnumShellItems,ApplicationActivationManager,IApplicationActivationManager,AO_NONE,BHID_EnumItems,FOLDERID_Programs,FOLDERID_CommonPrograms,FOLDERID_AppsFolder,KNOWN_FOLDER_FLAG,SIGDN_NORMALDISPLAY};
use windows::Win32::UI::Shell::PropertiesSystem::PSGetPropertyKeyFromName;
fn wide(value:&OsStr)->Vec<u16>{value.encode_wide().chain(std::iter::once(0)).collect()}
fn shell_string(value:PWSTR)->Option<String>{if value.0.is_null(){return None}let result=unsafe{value.to_string()}.ok();unsafe{CoTaskMemFree(Some(value.0.cast()))};result}
fn canonical_image(path:&Path)->Option<PathBuf>{if !path.is_absolute()||!path.is_file()||!path.extension().is_some_and(|e|e.eq_ignore_ascii_case("exe")){return None}path.canonicalize().ok()}
fn reg(root:HKEY,key:&str)->Option<PathBuf>{
 let name:Vec<u16>=key.encode_utf16().chain(std::iter::once(0)).collect();let mut count=0u32;
 unsafe{RegGetValueW(root,PCWSTR(name.as_ptr()),PCWSTR::null(),RRF_RT_REG_SZ,None,None,Some(&mut count))}.ok().ok()?;
 if count==0||count%2!=0||count>65536{return None}
 let mut buf=vec![0u16;(count/2) as usize];unsafe{RegGetValueW(root,PCWSTR(name.as_ptr()),PCWSTR::null(),RRF_RT_REG_SZ,None,Some(buf.as_mut_ptr().cast()),Some(&mut count))}.ok().ok()?;
 let n=buf.iter().position(|v|*v==0)?;let value=String::from_utf16(&buf[..n]).ok()?;let path=PathBuf::from(value.trim_matches('"'));canonical_image(&path)?;Some(path)
}
fn same_image(path:&Path,pid:u32)->bool{probe::image_path(pid).and_then(|p|PathBuf::from(p).canonicalize().ok()).is_some_and(|image|image.as_os_str().to_string_lossy().eq_ignore_ascii_case(&path.as_os_str().to_string_lossy()))}
fn evidence(h:HWND)->Option<Window>{if h.0.is_null(){return None}let(pid,_)=probe::owner_of(h);Some(Window{handle:h.0 as isize,pid,creation:probe::start_time(pid)?})}
fn link_target(shortcut:&Path)->Option<PathBuf>{
 let link:IShellLinkW=unsafe{CoCreateInstance(&ShellLink,None,CLSCTX_INPROC_SERVER)}.ok()?;
 let persist:IPersistFile=link.cast().ok()?;let path=wide(shortcut.as_os_str());unsafe{persist.Load(PCWSTR(path.as_ptr()),STGM_READ)}.ok()?;
 let mut buf=vec![0u16;32768];unsafe{link.GetPath(&mut buf,std::ptr::null_mut(),0)}.ok()?;
 let end=buf.iter().position(|x|*x==0)?;canonical_image(&PathBuf::from(OsString::from_wide(&buf[..end])))
}
fn walk_shortcuts(path:&Path,root:&Path,labels:&[String],out:&mut Vec<Application>){
 let Ok(entries)=fs::read_dir(path)else{return};
 for entry in entries.flatten(){let Ok(kind)=entry.file_type()else{continue};if kind.is_symlink(){continue}
  let item=entry.path();let Ok(canonical)=item.canonicalize()else{continue};if !canonical.starts_with(root){continue}
  if kind.is_dir(){walk_shortcuts(&item,root,labels,out);continue}
  if !kind.is_file()||!item.extension().is_some_and(|e|e.eq_ignore_ascii_case("lnk")){continue}
  if !item.file_stem().is_some_and(|n|labels.iter().any(|label|label==&n.to_string_lossy().trim().to_lowercase())){continue}
  if let Some(image)=link_target(&item){let display=item.file_stem().map(|s|s.to_string_lossy().into_owned()).unwrap_or_default();out.push(Application::Shortcut{shortcut:item,image,display})}
 }
}
fn shortcuts(labels:&[String])->Result<Option<Application>,()>{
 let mut all=Vec::new();for folder in [&FOLDERID_Programs,&FOLDERID_CommonPrograms]{
  let Some(path)=unsafe{SHGetKnownFolderPath(folder,KNOWN_FOLDER_FLAG(0),None)}.ok().and_then(shell_string)else{continue};let root=PathBuf::from(path);let Ok(canonical)=root.canonicalize()else{continue};walk_shortcuts(&root,&canonical,labels,&mut all);
 }
 let mut unique=Vec::<Application>::new();for candidate in all{if !unique.iter().any(|e|e.image()==candidate.image()){unique.push(candidate)}}
 match unique.len(){0=>Ok(None),1=>Ok(unique.pop()),_=>Err(())}
}
fn apps_folder(labels:&[String])->Option<Application>{
 let folder:IShellItem=unsafe{SHGetKnownFolderItem(&FOLDERID_AppsFolder,KNOWN_FOLDER_FLAG(0),None)}.ok()?;
 let items:IEnumShellItems=unsafe{folder.BindToHandler(None::<&IBindCtx>,&BHID_EnumItems)}.ok()?;
 let mut key=Default::default();unsafe{PSGetPropertyKeyFromName(w!("System.AppUserModel.ID"),&mut key)}.ok()?;
 let mut ids=Vec::<(String,String)>::new();
 loop{let mut row=[None];let mut n=0u32;if unsafe{items.Next(&mut row,Some(&mut n))}.is_err()||n!=1{break}
  let Some(item)=row[0].take()else{continue};let label=unsafe{item.GetDisplayName(SIGDN_NORMALDISPLAY)}.ok().and_then(shell_string).unwrap_or_default();
  let Ok(prop)=item.cast::<IShellItem2>()else{continue};let Some(id)=unsafe{prop.GetString(&key)}.ok().and_then(shell_string)else{continue};
  if !id.is_empty()&&labels.iter().any(|v|v==&label.trim().to_lowercase()||v==&id.to_lowercase())&&!ids.iter().any(|(known,_)|known==&id){ids.push((id,label))}
 }
 (ids.len()==1).then(||{let(aumid,display)=ids.remove(0);Application::Packaged{aumid,display}})
}
struct Process(HANDLE);impl Drop for Process{fn drop(&mut self){let _=unsafe{CloseHandle(self.0)};}}
fn process_aumid(pid:u32)->Option<String>{
 let process=Process(unsafe{OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION,false,pid)}.ok()?);let mut count=0u32;
 let _=unsafe{GetApplicationUserModelId(process.0,&mut count,None)};if count==0||count>65536{return None}
 let mut buf=vec![0u16;count as usize];let code=unsafe{GetApplicationUserModelId(process.0,&mut count,Some(PWSTR(buf.as_mut_ptr())))};if code.0!=0{return None}
 let end=buf.iter().position(|x|*x==0)?;String::from_utf16(&buf[..end]).ok()
}
#[derive(Debug)]pub enum Application{Executable{registered:PathBuf,image:PathBuf,display:String},Shortcut{shortcut:PathBuf,image:PathBuf,display:String},Packaged{aumid:String,display:String}}
impl Application{
 fn image(&self)->Option<&Path>{match self{Self::Executable{image,..}|Self::Shortcut{image,..}=>Some(image),_=>None}}
 fn matches(&self,pid:u32)->bool{match self{Self::Executable{image,..}|Self::Shortcut{image,..}=>same_image(image,pid),Self::Packaged{aumid,..}=>process_aumid(pid).is_some_and(|p|p.eq_ignore_ascii_case(aumid))}}
}
pub struct WindowsApps;
impl WindowsApps{pub fn new()->Result<Self,String>{freefall_windows::win::init()?;Ok(Self)}}
impl RegisteredApps for WindowsApps{
 type App=Application;
 fn resolve(&self,raw:&str)->Option<Application>{
  let cleaned=raw.trim().to_lowercase();if cleaned.is_empty()||cleaned.len()>512||cleaned.chars().any(char::is_control){return None}
  let(exe,alias):(Option<String>,Option<&str>)=match cleaned.as_str(){"edge"|"microsoft edge"=>(Some("msedge.exe".into()),Some("microsoft edge")),"chrome"|"google chrome"=>(Some("chrome.exe".into()),Some("google chrome")),"firefox"|"mozilla firefox"=>(Some("firefox.exe".into()),Some("mozilla firefox")),"notepad"|"记事本"=>(Some("notepad.exe".into()),Some("notepad")),"settings"|"设置"|"系统设置"=>(None,Some("settings")),other=>{let exe=(other.len()<=80&&other.bytes().all(|c|c.is_ascii_alphanumeric()||matches!(c,b'-'|b'_'|b'.'))).then(||if other.ends_with(".exe"){other.into()}else{format!("{other}.exe")});(exe,None)}};
  if let Some(key)=exe{let path=format!("Software\\Microsoft\\Windows\\CurrentVersion\\App Paths\\{key}");if let Some(registered)=reg(HKEY_CURRENT_USER,&path).or_else(||reg(HKEY_LOCAL_MACHINE,&path)){let image=canonical_image(&registered)?;let display=image.file_stem().map(|s|s.to_string_lossy().into_owned()).unwrap_or_default();return Some(Application::Executable{registered,image,display})}}
  let mut labels=vec![cleaned];if let Some(a)=alias{if !labels.iter().any(|s|s==a){labels.push(a.into())}}if labels.iter().any(|s|s=="settings"){labels.push("设置".into())}
  match shortcuts(&labels){Ok(Some(a))=>Some(a),Ok(None)=>apps_folder(&labels),Err(())=>None}
 }
 fn windows(&self,app:&Application)->Vec<Window>{probe::raw_windows().into_iter().filter(|raw|raw.visible&&!raw.cloaked&&!raw.tool).filter_map(|raw|{let w=evidence(probe::hwnd(raw.hwnd))?;app.matches(w.pid).then_some(w)}).collect()}
 fn foreground(&self)->Option<Window>{let h=unsafe{GetForegroundWindow()};let raw=probe::raw_windows().into_iter().find(|raw|raw.hwnd==h.0 as isize&&raw.visible&&!raw.cloaked&&!raw.iconic&&!raw.tool)?;evidence(probe::hwnd(raw.hwnd))}
 fn display_name(&self,app:&Application)->Option<String>{Some(match app{Application::Executable{display,..}|Application::Shortcut{display,..}|Application::Packaged{display,..}=>display.clone()})}
 fn activate(&mut self,app:&Application,target:&Window)->bool{self.activate_interruptible(app,target,&||false)}
 fn activate_interruptible(&mut self,app:&Application,target:&Window,stop:&dyn Fn()->bool)->bool{
  let h=probe::hwnd(target.handle);let same=||evidence(h).as_ref()==Some(target)&&app.matches(target.pid);
  if stop()||!same(){return false}
  let mut submitted=false;
  if unsafe{IsIconic(h)}.as_bool(){
   submitted=unsafe{ShowWindowAsync(h,SW_RESTORE)}.as_bool();
   if submitted{
    // Restore is asynchronous; only a matching live window may receive the
    // single subsequent foreground request. Never relaunch on ambiguity.
    let due=Instant::now()+Duration::from_millis(750);
    while !stop()&&same()&&unsafe{IsIconic(h)}.as_bool()&&Instant::now()<due{std::thread::sleep(Duration::from_millis(20))}
    if stop()||!same()||unsafe{IsIconic(h)}.as_bool(){return submitted}
   }
  }
  if stop()||!same(){return submitted}
  unsafe{SetForegroundWindow(h)}.as_bool()||submitted
 }
 #[cfg(feature="owner-effects")]fn open_auxiliary(&mut self,target:&super::targets::AuxiliaryTarget,activate:bool,stop:&dyn Fn()->bool)->super::targets::AuxiliaryOutcome{auxiliary::open(self,target,activate,stop)}
 fn launch(&mut self,app:&Application)->bool{
  let path=match app{
   Application::Executable{registered,image,..}=>{if canonical_image(registered).as_ref()!=Some(image){return false}registered},
   Application::Shortcut{shortcut,image,..}=>{if link_target(shortcut).as_ref()!=Some(image){return false}shortcut},
   Application::Packaged{aumid,..}=>{let Some(Application::Packaged{aumid:id,..})=apps_folder(&[aumid.to_lowercase()])else{return false};if id!=*aumid{return false}let Ok(manager):Result<IApplicationActivationManager,_>=(unsafe{CoCreateInstance(&ApplicationActivationManager,None,CLSCTX_INPROC_SERVER)})else{return false};let id=wide(OsStr::new(aumid));return unsafe{manager.ActivateApplication(PCWSTR(id.as_ptr()),PCWSTR::null(),AO_NONE)}.is_ok()}
  };let target=wide(path.as_os_str());let handle=unsafe{ShellExecuteW(None,w!("open"),PCWSTR(target.as_ptr()),PCWSTR::null(),PCWSTR::null(),SW_SHOWNORMAL)};handle.0 as isize>32
 }
}
#[cfg(test)]mod actual_windows_tests{
 use super::*;use std::time::Duration;
 #[test]fn actual_registered_fixture_receives_foreground(){if std::env::var("KOUWEN_WINDOWS_E2E").as_deref()!=Ok("1"){return}let Ok(key)=std::env::var("KOUWEN_WINDOWS_REGISTERED_FIXTURE")else{return};let mut native=WindowsApps::new().unwrap();assert!(native.resolve(&key).is_some());let observed=super::super::open(&mut native,&key,Duration::from_secs(5));assert!(matches!(observed,super::super::ResultState::Active(_)|super::super::ResultState::Launched(_)),"foreground unverified: {observed:?}")}
}

#[cfg(feature="owner-effects")]#[path="auxiliary_win.rs"]mod auxiliary;
