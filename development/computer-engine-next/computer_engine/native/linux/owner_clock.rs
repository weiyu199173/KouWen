//! Local Linux CLOCK_MONOTONIC identity. Never infer capture time from
//! arrival at the Brain/Host. The hash is local owner-wire metadata, not
//! model context or a credential.
#[cfg(target_os="linux")]
pub fn clock_ref()->Option<String>{
    let boot=std::fs::read_to_string("/proc/sys/kernel/random/boot_id").ok()?;
    let ns=std::fs::read_link("/proc/self/ns/time").ok()?;
    let ns=ns.to_str()?;
    if boot.trim().is_empty()||!ns.starts_with("time:["){return None}
    let tag=format!("{}\n{}",boot.trim(),ns);
    Some(format!("linux-monotonic:{}",freefall_client_core::owner::sha256_hex(tag.as_bytes())))
}
#[cfg(not(target_os="linux"))]
pub fn clock_ref()->Option<String>{None}
#[cfg(target_os="linux")]
pub fn monotonic_ns()->Option<u64>{
    let mut t=libc::timespec{tv_sec:0,tv_nsec:0};
    // CLOCK_MONOTONIC, not realtime or a per-process Instant origin.
    if unsafe{libc::clock_gettime(libc::CLOCK_MONOTONIC,&mut t)}!=0||t.tv_sec<0||t.tv_nsec<0||t.tv_nsec>=1_000_000_000{return None}
    (t.tv_sec as u64).checked_mul(1_000_000_000)?.checked_add(t.tv_nsec as u64)
}
#[cfg(not(target_os="linux"))]
pub fn monotonic_ns()->Option<u64>{None}
#[cfg(all(test,target_os="linux"))]
mod tests{
 use super::*;
 #[test]fn actual_linux_time_namespace_clock_exists_and_is_monotonic(){
  let a=monotonic_ns().unwrap();let b=monotonic_ns().unwrap();assert!(b>=a);
  // Some isolated test kernels omit the time namespace link. In that
  // confirmed environment the production path must deny strict clock
  // identity instead of fabricating one. All available identity bytes
  // are still verified against the exact normal production derivation.
  match (std::fs::read_to_string("/proc/sys/kernel/random/boot_id"),std::fs::read_link("/proc/self/ns/time")){
   (Ok(boot),Ok(ns))=>{
    let n=ns.to_str().unwrap();assert!(!boot.trim().is_empty()&&n.starts_with("time:["));
    let expected=format!("linux-monotonic:{}",freefall_client_core::owner::sha256_hex(format!("{}\n{}",boot.trim(),n).as_bytes()));
    assert_eq!(clock_ref(),Some(expected));assert_eq!(clock_ref().unwrap().len(),80);
   },
   _=>assert_eq!(clock_ref(),None),
  }
 }
}
