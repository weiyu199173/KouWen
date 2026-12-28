//! Exact installed compositor artifact fingerprint for local diagnostics only.
//! A process name or startup /proc snapshot is never admission authority.
use std::{fs::{self,File,OpenOptions},io::Read,os::unix::fs::{MetadataExt,OpenOptionsExt},path::{Path,PathBuf}};

const MAX_MAPS:u64=2*1024*1024;
const MAX_ELF:u64=32*1024*1024;
#[derive(Clone,Debug,PartialEq,Eq)]
struct Mapping{path:PathBuf,major:u32,minor:u32,inode:u64}
fn selected_mapping(maps:&str,family:&str,exe:&Path)->Option<Mapping>{
    let mut selected=None;
    for row in maps.lines(){
        let mut fields=row.split_whitespace();
        let (Some(_range),Some(perms),Some(_offset),Some(dev),Some(ino),Some(name))=(
            fields.next(),fields.next(),fields.next(),fields.next(),fields.next(),fields.next())else{continue};
        let p=Path::new(name);
        let candidate=match family{
            "gnome-shell"=>p.file_name().and_then(|x|x.to_str()).is_some_and(|x|
                x.starts_with("libmutter-")&&(x.contains(".so.")||x.ends_with(".so"))),
            "kwin-wayland"=>p==exe,
            _=>false,
        };
        if !candidate||perms.as_bytes().get(2)!=Some(&b'x'){continue}
        // No deleted file, path with ambiguous fields, inaccessible or
        // non-absolute object can be treated as this fingerprint.
        if !p.is_absolute()||fields.next().is_some(){return None}
        let (maj,min)=dev.split_once(':')?;
        let m=Mapping{path:p.to_owned(),major:u32::from_str_radix(maj,16).ok()?,
            minor:u32::from_str_radix(min,16).ok()?,inode:ino.parse().ok()?};
        if m.inode==0||selected.as_ref().is_some_and(|prior|prior!=&m){return None}
        selected=Some(m);
    }
    selected
}
fn limited_string(p:&Path,cap:u64)->Option<String>{
    let mut out=String::new();
    File::open(p).ok()?.take(cap+1).read_to_string(&mut out).ok()?;
    (out.len() as u64<=cap).then_some(out)
}
fn process_start(p:&Path)->Option<u64>{
    // proc/<pid>/stat field 22, even when comm has spaces or ')' in it.
    let text=limited_string(&p.join("stat"),8192)?;
    text.rsplit_once(')')?.1.split_whitespace().nth(19)?.parse().ok()
}
fn matching_file(meta:&fs::Metadata,m:&Mapping)->bool{
    meta.is_file()&&meta.ino()==m.inode&&libc::major(meta.dev())==m.major&&libc::minor(meta.dev())==m.minor
}
fn snapshot(meta:&fs::Metadata)->(u64,u64,u64,i64,i64,i64,i64){
    (meta.dev(),meta.ino(),meta.len(),meta.mtime(),meta.mtime_nsec(),meta.ctime(),meta.ctime_nsec())
}
/// Read only the mapped code artifact, once per actual selected portal producer.
/// For GNOME the screencast implementation is in loaded libmutter, not merely
/// gnome-shell's executable. KDE executable is an incomplete diagnostic; its
/// actual loaded screencast implementation still needs a separate review.
pub(crate) fn artifact_sha256(proc:&Path,family:&str)->Option<[u8;32]>{
    if !matches!(family,"gnome-shell"|"kwin-wayland")
        ||fs::metadata(proc).ok()?.uid()!=unsafe{libc::geteuid()}{return None}
    let start=process_start(proc)?;
    let exe=fs::read_link(proc.join("exe")).ok()?;
    let mapping=selected_mapping(&limited_string(&proc.join("maps"),MAX_MAPS)?,family,&exe)?;
    // View the actual selected process's filesystem namespace, but verify
    // the opened inode/dev against the live executable mapping. No path,
    // PID, maps, package DB, ELF bytes or user identifier leaves this module.
    let relative=mapping.path.strip_prefix("/").ok()?;
    let path=proc.join("root").join(relative);
    let mut f=OpenOptions::new().read(true).custom_flags(libc::O_NONBLOCK|libc::O_CLOEXEC).open(path).ok()?;
    let before=f.metadata().ok()?;
    if !matching_file(&before,&mapping)||before.len()==0||before.len()>MAX_ELF{return None}
    let mut bytes=Vec::with_capacity(before.len() as usize);
    (&mut f).take(MAX_ELF+1).read_to_end(&mut bytes).ok()?;
    if bytes.len() as u64!=before.len()||!bytes.starts_with(b"\x7fELF")
        ||snapshot(&before)!=snapshot(&f.metadata().ok()?)
        ||process_start(proc)!=Some(start)||fs::read_link(proc.join("exe")).ok()!=Some(exe.clone())
        ||selected_mapping(&limited_string(&proc.join("maps"),MAX_MAPS)?,family,&exe)!=Some(mapping){return None}
    let h=freefall_client_core::owner::sha256_hex(&bytes);
    let mut out=[0u8;32];
    for (i,b) in out.iter_mut().enumerate(){*b=u8::from_str_radix(&h[2*i..2*i+2],16).ok()?;}
    Some(out)
}
#[cfg(test)]
mod tests{
 use super::*;
 #[test]fn actual_code_mapping_not_another_library_or_unmapped_shell(){
    let maps="1000-2000 r--p 0000 08:01 9 /usr/lib/libmutter-16.so.0\n2000-3000 r-xp 1000 08:01 9 /usr/lib/libmutter-16.so.0\n3000-4000 r-xp 0000 08:01 10 /usr/bin/gnome-shell";
    let m=selected_mapping(maps,"gnome-shell",Path::new("/usr/bin/gnome-shell")).unwrap();
    assert_eq!((m.major,m.minor,m.inode),(8,1,9));
    assert!(selected_mapping(maps,"unknown",Path::new("/usr/bin/gnome-shell")).is_none());
    assert!(selected_mapping("1000-2000 r--p 0 08:01 9 /usr/lib/libmutter-16.so.0","gnome-shell",Path::new("/usr/bin/gnome-shell")).is_none());
 }
 #[test]fn deleted_ambiguous_or_zero_inode_objects_refused(){
    let a="1000-2000 r-xp 0 08:01 9 /usr/lib/libmutter-16.so.0";
    let b="3000-4000 r-xp 0 08:01 11 /usr/lib/libmutter-16.so.0";
    let e=Path::new("/usr/bin/gnome-shell");
    assert!(selected_mapping(&format!("{a}\n{b}"),"gnome-shell",e).is_none());
    assert!(selected_mapping(&format!("{a} (deleted)"),"gnome-shell",e).is_none());
    assert!(selected_mapping(&a.replace(" 9 "," 0 "),"gnome-shell",e).is_none());
 }
 #[test]fn kde_executable_is_only_exact_mapped_file(){
    let m=selected_mapping("1000-2000 r-xp 0 00:02 76 /usr/bin/kwin_wayland",
        "kwin-wayland",Path::new("/usr/bin/kwin_wayland")).unwrap();
    assert_eq!(m.inode,76);
    assert!(selected_mapping("1000-2000 r-xp 0 00:02 76 /usr/bin/kwin_wayland",
        "kwin-wayland",Path::new("/usr/bin/other")).is_none());
 }
}
