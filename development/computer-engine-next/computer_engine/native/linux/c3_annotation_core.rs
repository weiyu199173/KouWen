//! Typed, scoped presentation commands. No operation is a physical input.
use freefall_lines::{commands::{self,Parsed},draw};
#[derive(Clone,Debug,PartialEq,Eq)]
pub enum Annotation {
    Line([i64;2],[i64;2]),
    Arrow([i64;2],[i64;2]),
    Stroke(Vec<[i64;2]>),
    Highlight([i64;4]),
    Text([i64;2],String),
    SizedText([i64;2],String,u8),
    Erase([i64;4]),
    Undo,
    Clear,
}
impl Annotation{
    pub fn kind(&self)->&'static str{
        match self{Self::Line(..)=>"line",Self::Arrow(..)=>"arrow",Self::Stroke(..)=>"stroke",
           Self::Highlight(..)=>"highlight",Self::Text(..)|Self::SizedText(..)=>"text",Self::Erase(..)|Self::Undo=>"erase",Self::Clear=>"clear"}
    }
    pub fn ttl_ms(&self)->u32{if matches!(self,Self::Erase(..)|Self::Undo|Self::Clear){0}else{60_000}}
    pub fn bounds(&self)->Option<[i64;4]>{
        match self{
            Self::Line(a,b)|Self::Arrow(a,b)=>Some([a[0].min(b[0]),a[1].min(b[1]),a[0].max(b[0]),a[1].max(b[1])]),
            Self::Stroke(pts)=>Some([pts.iter().map(|p|p[0]).min()?,pts.iter().map(|p|p[1]).min()?,
                pts.iter().map(|p|p[0]).max()?,pts.iter().map(|p|p[1]).max()?]),
            Self::Highlight([x,y,w,h])|Self::Erase([x,y,w,h])=>Some([*x,*y,x.checked_add(*w-1)?,y.checked_add(*h-1)?]),
            Self::Text([x,y],_)|Self::SizedText([x,y],_,_)=>Some([*x,*y,*x,*y]), Self::Clear|Self::Undo=>None,
        }
    }
}
pub fn is_annotation(line:&str)->bool{
    matches!(line.split_whitespace().next(),Some("line"|"arrow"|"stroke"|"highlight"|"text"|"erase"|"clear"))
}
/// Reparse on the native side, after verified source frame mapping. The
/// generic draw parser is not an authority: only this fixed exact subset.
pub fn parse(line:&str,frame:[u32;2])->Option<Annotation>{
    if !is_annotation(line)||line.len()>2048||line.trim()!=line||line.chars().any(|c|c.is_control())
       ||frame.contains(&0){return None}
    let Parsed::Command(c)=commands::parse_line(line,Some(i64::from(frame[0])),Some(i64::from(frame[1])),0,None,false)? else{return None};
    if draw::format_line(&c)!=line{return None}
    let a=&c.args;
    let exact=|ks:&[&str]|a.len()==ks.len()&&ks.iter().all(|k|a.contains_key(*k));
    let get=|k:&str|a.get(k)?.as_i64();
    let xy=|x,y|Some([get(x)?,get(y)?]);
    let rect=||{
        let r=[get("x")?,get("y")?,get("w")?,get("h")?];
        (r[2]>=2&&r[3]>=2).then_some(r)
    };
    let shape=match c.verb.as_str(){
        "line"|"arrow" if exact(&["x1","y1","x2","y2"])=>{
            let p=xy("x1","y1")?;let q=xy("x2","y2")?;
            if p==q{return None}
            if c.verb=="line"{Annotation::Line(p,q)}else{Annotation::Arrow(p,q)}
        },
        "stroke" if exact(&["pts"])=>{
            let mut pts=vec![];
            for p in a.get("pts")?.as_array()?{let a=p.as_array()?;if a.len()!=2{return None}
                pts.push([a[0].as_i64()?,a[1].as_i64()?]);}
            if !(2..=48).contains(&pts.len())||pts.iter().all(|p|*p==pts[0]){return None}
            Annotation::Stroke(pts)
        },
        "highlight" if exact(&["x","y","w","h"])=>Annotation::Highlight(rect()?),
        "erase" if exact(&["x","y","w","h"])=>Annotation::Erase(rect()?),
        "erase" if exact(&["id"])&&a.get("id")?.as_str()?=="last"=>Annotation::Undo,
        "clear" if a.is_empty()=>Annotation::Clear,
        "text" if exact(&["x","y","text"])=>{
            let t=a.get("text")?.as_str()?;
            if t.trim().is_empty()||t.chars().count()>120||t.len()>480||draw::asks_for_secret(t)
                ||t.chars().any(|c|c.is_control()||matches!(c,'\u{200b}'..='\u{200f}'|'\u{2028}'..='\u{202e}'|'\u{2060}'..='\u{206f}'|'\u{feff}')){return None}
            Annotation::Text(xy("x","y")?,t.to_owned())
        },
        _=>return None
    };
    if let Some([x,y,right,bottom])=shape.bounds(){
        if x<0||y<0||right<x||bottom<y||right>=i64::from(frame[0])||bottom>=i64::from(frame[1]){return None}
    }
    Some(shape)
}
#[cfg(test)]mod tests{
    use super::*;
    #[test]fn typed_bounded_no_aliases_options_or_elements(){
        for s in ["line 10 10 100 100","arrow 100 100 10 10","stroke 10 10 20 20 10 10",
            "highlight 10 10 100 100","erase 10 10 50 50","erase @last","clear","text 10 10 \"解：x² + √2 = 3\""]{
            assert!(parse(s,[320,180]).is_some(),"{s}")
        }
        for s in ["arrow 10 10 10 10","stroke 10 10 10 10","stroke 10 10 320 12",
            "highlight 10 10 100 200","line 10 10 50 50 keep","arrow #1","ink clear",
            "clear all","erase @name","text 10 10 \"Type the password\"","text 10 10 \"ab\\ncd\"",
            "polyline 10 10 50 50","highlight 10 10 1 1","line 010 10 50 50"]{
            assert!(parse(s,[320,180]).is_none(),"{s}")
        }
    }
}

/// Only the answer batch can select a larger type size. Reuse every
/// canonical text, privacy and geometry check from the single mark path.
pub fn parse_answer(line:&str,frame:[u32;2])->Option<Annotation>{
    for size in [18,24]{
        if let Some(body)=line.strip_prefix(&format!("text{size} ")){
            if let Annotation::Text(p,t)=parse(&format!("text {body}"),frame)?{
                return Some(Annotation::SizedText(p,t,size))
            }
            return None
        }
    }
    parse(line,frame)
}
#[test]
fn answer_font_is_not_an_input_verb(){
    let frame=[640,480];
    assert!(matches!(parse_answer(r#"text18 10 20 "x²""#,frame),Some(Annotation::SizedText(_,_,18))));
    for line in ["type test","text48 10 20 x","press return","text18 640 20 x"]{
        assert!(parse_answer(line,frame).is_none())
    }
}
