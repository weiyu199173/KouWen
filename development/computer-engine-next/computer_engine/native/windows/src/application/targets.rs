//! Original Freefall link allowlist and native Windows local folder names.
//! Pure classification; actual OS folder/type/handler is still verified by the
//! native adapter. An invalid scheme is never tried as a registered app.
use freefall_lines::links::{link_error,PATH_REFUSED};
#[derive(Clone,Copy,Debug,PartialEq,Eq)]pub enum KnownFolder{Home,Desktop,Documents,Downloads,Pictures,Music,Videos,Public,Applications}
#[derive(Clone,Debug,PartialEq,Eq)]pub enum FolderSpec{Known(KnownFolder),HomeRelative(String),LocalAbsolute(String)}
#[derive(Clone,Debug,PartialEq,Eq)]pub enum AuxiliaryTarget{Link{url:String,scheme:String},Folder(FolderSpec)}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]pub enum AuxiliaryOutcome{Observed{foreground:bool},Submitted,Refused,Unavailable,Cancelled}
pub fn is_local_drive_path(s:&str)->bool{let b=s.as_bytes();b.len()>=3&&b[0].is_ascii_alphabetic()&&b[1]==b':'&&matches!(b[2],b'/'|b'\\')&&s[2..].chars().all(|c|!c.is_control()&&!matches!(c,':'|'*'|'?'|'"'|'<'|'>'|'|'))}
pub fn classify(name:&str)->Result<Option<AuxiliaryTarget>,String>{
 let n=name.trim();if n.is_empty()||n.chars().count()>200||n.chars().any(char::is_control){return Err("open_invalid_target".into())}
 if is_local_drive_path(n){return Ok(Some(AuxiliaryTarget::Folder(FolderSpec::LocalAbsolute(n.into()))))}
 if let Some(why)=link_error(n){return Err(why.into())}
 if n=="~"{return Ok(Some(AuxiliaryTarget::Folder(FolderSpec::Known(KnownFolder::Home))))}
 if n.starts_with("~/")||n.starts_with("~\\"){
  let rest=&n[2..];if rest.starts_with(['\\','/'])||rest.chars().any(|c|matches!(c,':'|'*'|'?'|'"'|'<'|'>'|'|')){return Err(PATH_REFUSED.into())}
  return Ok(Some(AuxiliaryTarget::Folder(FolderSpec::HomeRelative(rest.into()))))
 }
 if n.starts_with(['\\','/'])||n.contains(['\\','/'])&&!n.contains(':'){return Err(PATH_REFUSED.into())}
 if let Some((scheme,_))=n.split_once(':'){
  let scheme=scheme.to_ascii_lowercase();
  if matches!(scheme.as_str(),"http"|"https"|"mailto"){return Ok(Some(AuxiliaryTarget::Link{url:n.into(),scheme}))}
  return Err(freefall_lines::links::REFUSED.into())
 }
 let known=match n.to_ascii_lowercase().as_str(){
  "home"|"home folder"|"主目录"|"主文件夹"=>KnownFolder::Home,"desktop"|"桌面"=>KnownFolder::Desktop,
  "documents"|"文档"=>KnownFolder::Documents,"downloads"|"下载"=>KnownFolder::Downloads,
  "pictures"|"图片"=>KnownFolder::Pictures,"music"|"音乐"=>KnownFolder::Music,
  "movies"|"videos"|"视频"=>KnownFolder::Videos,"public"|"公共"=>KnownFolder::Public,
  "applications"|"应用程序"=>KnownFolder::Applications,_=>return Ok(None)
 };
 Ok(Some(AuxiliaryTarget::Folder(FolderSpec::Known(known))))
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn original_links_and_windows_only_local_paths(){
  for ok in ["https://example.org/path","http://127.0.0.1:8000/","mailto:user@example.org?subject=hello"]{assert!(matches!(classify(ok).unwrap(),Some(AuxiliaryTarget::Link{..})))}
  for bad in ["file:///C:/test","ms-settings:","javascript:x","https://u:p@example.org","mailto:a@b.com?bcc=c@d.com","https://x/%0a","\\\\server\\share","//server/share","\\\\?\\C:\\x","C:relative","~/setup.exe","~\\server\\x.lnk","~//server","~/C:/file"]{assert!(classify(bad).is_err(),"{bad}")}
  assert_eq!(classify("桌面").unwrap(),Some(AuxiliaryTarget::Folder(FolderSpec::Known(KnownFolder::Desktop))));
  assert!(matches!(classify("C:\\Users\\User\\Documents").unwrap(),Some(AuxiliaryTarget::Folder(FolderSpec::LocalAbsolute(_)))));
  assert!(matches!(classify("~\\Documents").unwrap(),Some(AuxiliaryTarget::Folder(FolderSpec::HomeRelative(_)))));
  assert_eq!(classify("Edge").unwrap(),None);
 }
}
