//! Original copy X Y W H picture from the model's exact already-sent frame.
//! No extra screenshot, stored frame, or read of previous clipboard content.
use freefall_client_core::protocol::WireCommand;
use freefall_lines::commands::{self,Parsed};
pub const MAX_PNG:usize=12*1024*1024;
#[derive(Clone,PartialEq,Eq)]pub struct Picture{pub png:Vec<u8>,pub size:[u32;2]}
impl std::fmt::Debug for Picture{fn fmt(&self,f:&mut std::fmt::Formatter<'_>)->std::fmt::Result{f.debug_struct("Picture").field("png",&"<not logged>").field("size",&self.size).finish()}}
#[derive(Clone,Copy,Debug,PartialEq,Eq)]pub struct ClipboardReceipt{pub png:bool,pub dib:bool}
fn digit(c:u8)->Option<u8>{match c{b'A'..=b'Z'=>Some(c-b'A'),b'a'..=b'z'=>Some(c-b'a'+26),b'0'..=b'9'=>Some(c-b'0'+52),b'+'=>Some(62),b'/'=>Some(63),_=>None}}
/// Strict canonical base64 (the existing server uses standard b64encode).
/// Bound before allocation; no MIME line wrapping or arbitrary payload.
fn decode(raw:&str)->Result<Vec<u8>,String>{
 let b=raw.as_bytes();let bad=||"bad_command: invalid picture encoding".to_string();
 if b.is_empty()||b.len()%4!=0||b.len()>MAX_PNG.div_ceil(3)*4{return Err(bad())}
 let mut out=Vec::with_capacity((b.len()/4)*3);let n=b.len()/4;
 for (i,q) in b.chunks_exact(4).enumerate(){
  let a=digit(q[0]).ok_or_else(bad)?;let d=digit(q[1]).ok_or_else(bad)?;
  out.push((a<<2)|(d>>4));
  match (q[2],q[3]){
   (b'=',b'=') if i+1==n&&d&15==0=>{},
   (x,b'=') if i+1==n=>{let v=digit(x).ok_or_else(bad)?;if v&3!=0{return Err(bad())}out.push((d<<4)|(v>>2));},
   (x,y)=>{let v=digit(x).ok_or_else(bad)?;let w=digit(y).ok_or_else(bad)?;out.push((d<<4)|(v>>2));out.push((v<<6)|w);}
  }
  if out.len()>MAX_PNG{return Err(bad())}
 }Ok(out)
}
fn png_size(png:&[u8])->Option<[u32;2]>{
 if png.len()<33||!png.starts_with(b"\x89PNG\r\n\x1a\n")||png.get(8..12)!=Some(&13u32.to_be_bytes())||png.get(12..16)!=Some(b"IHDR"){return None}
 let w=u32::from_be_bytes(png[16..20].try_into().ok()?);let h=u32::from_be_bytes(png[20..24].try_into().ok()?);(w>0&&h>0).then_some([w,h])
}
pub fn prepare(cmd:&WireCommand,source:[u32;2])->Result<Picture,String>{
 let bad=||"bad_command: copy came without the specified picture".to_string();
 let parsed=commands::parse_line(&cmd.line,Some(i64::from(source[0])),Some(i64::from(source[1])),0,None,true).ok_or_else(bad)?;
 let p=match parsed{Parsed::Command(c) if c.verb=="copy"=>c,Parsed::Rejected(r)=>return Err(r.reason),_=>return Err(bad())};
 let n=|key:&str|p.args.get(key).and_then(serde_json::Value::as_i64).ok_or_else(bad);
 let(x,y,w,h)=(n("x")?,n("y")?,n("w")?,n("h")?);
 let cw=x.saturating_add(w).min(i64::from(source[0]))-x.max(0);let ch=y.saturating_add(h).min(i64::from(source[1]))-y.max(0);
 if cw<2||ch<2{return Err(bad())}let expected=[u32::try_from(cw).map_err(|_|bad())?,u32::try_from(ch).map_err(|_|bad())?];
 let image=cmd.image.as_ref().ok_or_else(bad)?;let png=decode(&image.png)?;
 if png_size(&png)!=Some(expected)||image.width.is_some_and(|v|v!=expected[0])||image.height.is_some_and(|v|v!=expected[1]){return Err(bad())}
 Ok(Picture{png,size:expected})
}
#[cfg(windows)]pub mod win;
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn strict_base64_and_size_limit(){assert_eq!(decode("TQ==").unwrap(),b"M");assert_eq!(decode("TWE=").unwrap(),b"Ma");assert_eq!(decode("TWFu").unwrap(),b"Man");for b in ["TQ=A","TQ==AAAA","TQ","TR==","TWF=","T Q=","===="]{assert!(decode(b).is_err(),"{b}")}}
 #[test]fn png_header_requires_actual_exact_crop(){let mut png=b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR".to_vec();png.extend(20u32.to_be_bytes());png.extend(30u32.to_be_bytes());png.extend([8,2,0,0,0,0,0,0,0]);assert_eq!(png_size(&png),Some([20,30]));png[12]=b'X';assert!(png_size(&png).is_none());}
}
