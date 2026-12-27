//! Original Freefall answer blocks and in-display placement, native Windows
//! rendering consumes these blocks; links are plain text, never clickable.
use super::{Mark,Rect,Shape};
#[derive(Clone,Debug,PartialEq,Eq)]pub enum Block{Heading(u8,String),Paragraph(String),Bullet(String),Numbered(u16,String),Code(String),Rule}
fn flush(out:&mut Vec<Block>,para:&mut Vec<String>){if !para.is_empty(){out.push(Block::Paragraph(para.join(" ")));para.clear();}}
pub fn parse(text:&str)->Vec<Block>{let mut out=vec![];let mut para=vec![];let mut code:Option<Vec<String>>=None;
 for raw in text.replace("\r\n","\n").split('\n'){let line=raw.trim();if line.starts_with("```"){if let Some(c)=code.take(){out.push(Block::Code(c.join("\n")))}else{flush(&mut out,&mut para);code=Some(vec![])}continue}if let Some(c)=code.as_mut(){c.push(raw.to_owned());continue}if line.is_empty(){flush(&mut out,&mut para);continue}
  let n=line.bytes().take_while(|b|*b==b'#').count();if (1..=3).contains(&n)&&line.get(n..).is_some_and(|s|s.starts_with(char::is_whitespace)){flush(&mut out,&mut para);out.push(Block::Heading(n as u8,line[n..].trim().to_owned()));continue}
  if line=="---"||line=="***"{flush(&mut out,&mut para);out.push(Block::Rule);continue}
  if let Some(rest)=line.strip_prefix('-').or_else(||line.strip_prefix('*')).or_else(||line.strip_prefix('•')).filter(|s|s.starts_with(char::is_whitespace)){flush(&mut out,&mut para);out.push(Block::Bullet(rest.trim().to_owned()));continue}
  let n=line.bytes().take_while(|b|b.is_ascii_digit()).count();if (1..=3).contains(&n){if let Some(rest)=line.get(n..).and_then(|s|s.strip_prefix('.').or_else(||s.strip_prefix(')'))).filter(|s|s.starts_with(char::is_whitespace)){flush(&mut out,&mut para);out.push(Block::Numbered(line[..n].parse().unwrap_or(1),rest.trim().to_owned()));continue}}
  para.push(line.to_owned());
 }if let Some(c)=code{out.push(Block::Code(c.join("\n")))}flush(&mut out,&mut para);out}
/// Plain inert text representation of inline Markdown, preserving code text
/// and link labels. Native cards never execute a model-authored hyperlink.
pub fn inline(text:&str)->String{let mut out=String::new();let mut rest=text;while !rest.is_empty(){if let Some(link)=rest.strip_prefix('['){if let Some(end)=link.find("]("){if let Some(close)=link[end+2..].find(')'){out.push_str(&link[..end]);rest=&link[end+2+close+1..];continue}}}
 let mut matched=false;for mark in ["**","__","*","_","`"]{if let Some(after)=rest.strip_prefix(mark){if let Some(end)=after.find(mark){if end>0{out.push_str(&after[..end]);rest=&after[end+mark.len()..];matched=true;break}}}}if matched{continue}let c=rest.chars().next().unwrap();out.push(c);rest=&rest[c.len_utf8()..];}out}
pub fn icon(name:&str)->&'static str{match name{
 "star"|"star.fill"=>"★","checkmark"|"checkmark.circle"|"checkmark.circle.fill"=>"✓","xmark"|"xmark.circle"|"xmark.circle.fill"=>"×","info.circle"|"info.circle.fill"=>"ⓘ","questionmark.circle"=>"?","lightbulb"|"lightbulb.fill"=>"✦","arrow.right"|"arrow.right.circle"=>"→","arrow.left"=>"←","arrow.up"=>"↑","arrow.down"=>"↓","book"|"book.fill"=>"▤","heart"|"heart.fill"=>"♥","magnifyingglass"=>"⌕",_=>"•"}}
pub fn card_text(mark:&Mark)->Option<&str>{match &mark.shape{Shape::Card(_,text)|Shape::Answer(_,text)=>Some(text),_=>None}}
/// Display-fit card geometry: right, left, below, then clamp within the exact
/// currently permitted area; free answer at its top-right (upstream Mac).
pub fn card_area(mark:&Mark)->Option<Rect>{let(anchor,wide)=match &mark.shape{Shape::Answer(p,_)=> (*p,true),Shape::Card(p,_)=> (Some(*p),false),_=>return None};let clip=anchor.and_then(|p|mark.clips.iter().find(|r|p[0]>=r.x&&p[0]<=r.x+r.w&&p[1]>=r.y&&p[1]<=r.y+r.h)).or_else(||mark.clips.iter().max_by(|a,b|(a.w*a.h).total_cmp(&(b.w*b.h))))?;
 let margin=12f64.min(clip.w/8.).min(clip.h/8.);let area=Rect{x:clip.x+margin,y:clip.y+margin,w:clip.w-2.*margin,h:clip.h-2.*margin};if !area.valid(){return None}
 let w=(if wide{380.0_f64}else{280.0_f64}).min(area.w);let h=(if wide{420.0_f64}else{260.0_f64}).min(area.h);let (x,y)=if let Some(p)=anchor{let right=p[0]+14.;let left=p[0]-14.-w;let below=p[1]+14.;let mut r=(right,p[1]);for candidate in [(right,p[1]),(left,p[1]),(p[0],below)]{if candidate.0>=area.x&&candidate.0+w<=area.x+area.w{r=candidate;break}}r}else{(area.x+area.w-w,area.y)};
 Some(Rect{x:x.clamp(area.x,area.x+area.w-w),y:y.clamp(area.y,area.y+area.h-h),w,h})}
#[cfg(test)]mod tests{use super::*;
 #[test]fn original_markdown_blocks_and_inert_links(){assert_eq!(parse("# Heading\ntext\nnext\n\n- item\n3. step\n```\nx=1\n```\n---"),vec![Block::Heading(1,"Heading".into()),Block::Paragraph("text next".into()),Block::Bullet("item".into()),Block::Numbered(3,"step".into()),Block::Code("x=1".into()),Block::Rule]);assert_eq!(inline("**bold** [go](https://example.invalid) `code`"),"bold go code");assert_eq!(icon("star.fill"),"★");}
 #[test]fn answer_card_fits_small_negative_origin_display(){let m=Mark{shape:Shape::Answer(None,"answer".into()),clips:vec![Rect{x:-500.,y:0.,w:300.,h:220.}],expires_ms:6000,color:None,stroke:None,rich:Default::default()};let r=card_area(&m).unwrap();assert!(r.x>=-500.&&r.x+r.w<=-200.&&r.y>=0.&&r.y+r.h<=220.);}
}
