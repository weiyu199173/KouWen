"""Layer explicit C3 annotation capability over the original native X11 circle."""
from pathlib import Path
from .patch_c3_x11_mark import once

def core(s):
    s=once(s,'    fn c3_mark_available(&self)->bool{false}', '''    fn c3_mark_available(&self)->bool{false}
    fn c3_annotation_available(&self)->bool{false}
    fn c3_annotation_text_available(&self)->bool{false}
    fn c3_annotation(&mut self,_seq:u32,_shape:&crate::c3_annotation::Annotation)->Result<C3MarkReceipt,String>{Err("native C3 annotation unavailable".into())}
    // Only the authentic A batch passes first-mark policy; C marks remain
    // independent. The default implementation preserves old test backends.
    fn c3_answer_annotation(&mut self,seq:u32,shape:&crate::c3_annotation::Annotation,_first:Option<bool>)->Result<C3MarkReceipt,String>{self.c3_annotation(seq,shape)}''')
    # Native presentation retains only signed geometry, not screenshot bytes.
    s=once(s,'    native_c3_mark_capable:bool,','    c3_answer_frames:VecDeque<(u32,Mapping,u64,u64,u64)>,\n    native_c3_mark_capable:bool,')
    s=once(s,'native_c3_mark_capable:false,','c3_answer_frames:VecDeque::new(),native_c3_mark_capable:false,')
    s=once(s,'                let mut data=serde_json::to_value(&meta).map_err(|_|"frame geometry metadata")?;','''                if self.cfg.c3_goal&&signature.is_some()&&g.clock_ref.as_ref()==self.native_command_clock_ref.as_ref(){
                    if let Some(ns)=g.captured_mono_ns{
                        let m=Mapping{region:plan.region,frame:size};
                        if self.c3_answer_frames.back().is_some_and(|r|r.0.checked_add(1)!=Some(seq)||r.1!=m
                            ||r.2!=self.capture_epoch||r.3!=self.geometry_revision||r.4>ns){self.c3_answer_frames.clear();}
                        self.c3_answer_frames.push_back((seq,m,self.capture_epoch,self.geometry_revision,ns));
                        while self.c3_answer_frames.len()>128||self.c3_answer_frames.front().is_some_and(|r|ns.saturating_sub(r.4)>8_000_000_000){self.c3_answer_frames.pop_front();}
                    }else{self.c3_answer_frames.clear();}
                }else{self.c3_answer_frames.clear();}
                let mut data=serde_json::to_value(&meta).map_err(|_|"frame geometry metadata")?;''')
    s=once(s,'    native_c3_mark_capable:bool,','    native_c3_mark_capable:bool,\n    native_c3_annotation_capable:bool,\n    native_c3_annotation_text_capable:bool,')
    s=once(s,'native_c3_mark_capable:false,','native_c3_mark_capable:false,native_c3_annotation_capable:false,native_c3_annotation_text_capable:false,')
    s=once(s,'        self.native_c3_mark_capable=scoped&&self.cfg.c3_goal&&effects.c3_mark_available();','''        self.native_c3_mark_capable=scoped&&self.cfg.c3_goal&&effects.c3_mark_available();
        self.native_c3_annotation_capable=self.native_c3_mark_capable&&effects.c3_annotation_available();
        self.native_c3_annotation_text_capable=self.native_c3_annotation_capable&&effects.c3_annotation_text_available();''')
    s=once(s,'            if self.native_c3_mark_capable{capabilities.push("kouwen.c3.mark.v1".into());}', '''            if self.native_c3_mark_capable{capabilities.push("kouwen.c3.mark.v1".into());}
            if self.native_c3_annotation_capable{capabilities.push("kouwen.c3.annotation.v1".into());}
            if self.native_c3_annotation_text_capable{capabilities.push("kouwen.c3.annotation-text.v1".into());capabilities.push("kouwen.c3.answer-overlay.v1".into());}''')
    s=once(s,'    fn run_c3_circle(&mut self,c:&WireCommand)->Result<Value,String>{','''    // A is presentation only. A released, still parked C handoff remains
    // an input barrier; it does not have to become an annotation barrier.
    fn c3_answer_overlay_wire(c:&WireCommand)->bool{
        c.mode==Some(Mode::Drive)&&c.line.starts_with("answer_overlay ")
          &&c.cmd_id.strip_prefix("answer_").is_some_and(|s|s.len()==32&&s.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b)))
    }
    fn c3_annotation_lane_current(&self,answer_overlay:bool)->bool{
        if !self.input_blocked(){return true}
        if !answer_overlay||!self.cfg.c3_goal||!self.owner_verified||self.stopped||self.release_is_unknown()
            ||!self.b.input.held().is_empty()||self.guard.tripped().is_some()||self.frames_held.is_some()
            ||self.c3_handoff_new_pending.is_some(){return false}
        let Some(p)=self.handoff_pause.as_ref()else{return false};
        // The positive native release must belong to the same authentic
        // wire handoff, and must still match actual current scope and mode.
        // Neither this check nor drawing consumes or resumes the pause.
        p.proved&&p.c3_released&&self.cfg.mode==p.mode&&self.cfg.scope==p.scope
          &&self.cfg.drive_consent&&self.cfg.drive_consent==p.drive_consent
          &&self.handoff_wire_binding.as_ref().is_some_and(|b|
            b.handoff_seq==p.seq&&b.handoff_id==p.id&&self.handoff_wire_generation==Some(b.owner_generation))
    }
    fn c3_answer_mapping(&self,seq:u32)->Option<Mapping>{
        let source=self.c3_answer_frames.iter().find(|r|r.0==seq)?;
        let latest=self.c3_answer_frames.back()?;
        let now=self.b.capture.owner_command_clock().filter(|n|n.valid()
            &&Some(&n.clock_ref)==self.native_command_clock_ref.as_ref())?.mono_ns;
        if Some(latest.0)!=self.native_frame_seq()||source.1!=latest.1||source.2!=self.capture_epoch
            ||source.3!=self.geometry_revision||latest.2!=source.2||latest.3!=source.3
            ||now.checked_sub(source.4)?>8_000_000_000||now.checked_sub(latest.4)?>3_000_000_000{return None}
        Some(source.1)
    }
    fn run_c3_annotation(&mut self,c:&WireCommand,answer_overlay:bool,answer_first:Option<bool>)->Result<Value,String>{
        use crate::c3_annotation::{self,Annotation};
        let err=||"actual reviewed C3 annotation unavailable".to_string();
        if !self.owner_verified||!self.c3_pointer_capable()||!self.native_c3_annotation_capable||self.stopped
           ||!self.c3_annotation_lane_current(answer_overlay)||self.guard.tripped().is_some()||self.frames_held.is_some()
           ||c.mode!=Some(self.cfg.mode)||c.confirmed.is_some()||c.activate.is_some()||c.target.is_some()
           ||c.element.is_some()||c.kouwen_focus.is_some()||c.kouwen_document_focus.is_some()
           ||c.kouwen_key_nav.is_some()||c.kouwen_detail.is_some()||(!answer_overlay&&self.handoff_active_tasks.len()!=1)
           ||self.native_detail_main_geometry_seq.is_none()||self.native_detail_main_geometry_seq!=self.native_frame_seq()
           ||self.selected_display_witness_current()!=self.native_display_signature{return Err(err())}
        if !answer_overlay&&self.cfg.c3_key_nav&&!self.c3_physical_source_current(c){return Err(err())}
        let seq=c.frame_seq.filter(|seq|c.seq==Some(*seq)).ok_or_else(err)?;
        let m=if answer_overlay{self.c3_answer_mapping(seq)}else{self.frames.iter().find(|(s,_)|*s==seq).map(|(_,m)|*m)}.ok_or_else(err)?;
        let (_,latest)=self.frames.back().ok_or_else(err)?;
        if m!=*latest||self.b.capture.display_bounds(self.cfg.scope.display())!=Some(m.region)
          ||!self.geometry_key.as_ref().is_some_and(|g|g.scope==self.cfg.scope&&g.hide==self.cfg.hide_password_managers){
            return Err(err())
        }
        let shape=if answer_overlay{c3_annotation::parse_answer(&c.line,m.frame)}else{c3_annotation::parse(&c.line,m.frame)}.ok_or_else(err)?;
        if matches!(shape,Annotation::Text(..)|Annotation::SizedText(..))&&!self.native_c3_annotation_text_capable{return Err(err())}
        if self.cfg.hide_password_managers&&!matches!(shape,Annotation::Clear){
            let hidden=privacy::hidden_rects(&self.b.capture.password_manager_windows_for(None),m.region);
            // The actual text footprint depends on native glyph metrics. Do
            // not admit it near protected windows; native also checks raster.
            if matches!(shape,Annotation::Text(..)|Annotation::SizedText(..))&&!hidden.is_empty(){return Err(err())}
            if let Some([x,y,right,bottom])=shape.bounds(){
                let (gx,gy)=m.to_global(x,y)?;let (gr,gb)=m.to_global(right,bottom)?;
                // Conservative margin for ink width and native arrow head.
                let pad=20.;
                if hidden.iter().any(|r|gx-pad<r[0]+r[2]&&r[0]<gr+pad&&gy-pad<r[1]+r[3]&&r[1]<gb+pad){return Err(err())}
            }
        }
        if self.poll_user()?!=Decision::Ignore||self.stopped||!self.c3_annotation_lane_current(answer_overlay){return Err(err())}
        let kind=shape.kind();let ttl=shape.ttl_ms();
        let effects=self.native_effects.as_mut().filter(|e|e.c3_annotation_available()).ok_or_else(err)?;
        let receipt=if answer_overlay{effects.c3_answer_annotation(seq,&shape,answer_first)}else{effects.c3_annotation(seq,&shape)}?;
        if receipt.v!=2||receipt.kind!=kind||!receipt.mapped||!receipt.input_passthrough
            ||receipt.frame_seq!=seq||receipt.ttl_ms!=ttl{
            if let Some(e)=self.native_effects.as_mut(){e.clear();}
            return Err(err())
        }
        self.mark_owner_visual_mutation();
        Ok(json!({"kouwen_c3_mark":receipt}))
    }
    fn run_c3_answer_overlay(&mut self,c:&WireCommand)->Result<Value,String>{
        let err=||"actual reviewed answer overlay unavailable".to_string();
        if !self.native_c3_annotation_text_capable||!c.cmd_id.strip_prefix("answer_").is_some_and(|s|s.len()==32&&s.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b)))||c.line.len()>8192{return Err(err())}
        let body=c.line.strip_prefix("answer_overlay ").ok_or_else(err)?;
        let mut lines:Vec<String>=serde_json::from_str(body).map_err(|_|err())?;
        if lines.is_empty()||lines.len()>8||lines.iter().skip(1).any(|l|l=="clear"||l=="retain")||!lines.iter().any(|l|l.starts_with("text ")||l.starts_with("text18 ")||l.starts_with("text24 ")){return Err(err())}
        let retain=lines.first().is_some_and(|l|l=="retain");
        if retain{lines.remove(0);}
        let seq=c.frame_seq.filter(|seq|c.seq==Some(*seq)).ok_or_else(err)?;
        let m=self.c3_answer_mapping(seq).ok_or_else(err)?;
        // Parse every primitive before clearing/drawing anything. The original
        // display mapper and renderer independently recheck each primitive.
        if lines.iter().any(|l|crate::c3_annotation::parse_answer(l,m.frame).is_none()){return Err(err())}
        let mut receipts=Vec::new();
        for (index,line) in lines.into_iter().enumerate(){
            let mut item=c.clone();item.line=line;
            let observed=self.run_c3_annotation(&item,true,(index==0).then_some(retain))?;
            receipts.push(observed.get("kouwen_c3_mark").cloned().ok_or_else(err)?);
        }
        Ok(json!({"kouwen_c3_answer_overlay":receipts}))
    }
    fn run_c3_circle(&mut self,c:&WireCommand)->Result<Value,String>{''')
    s=once(s,'        if self.handoff_pause.is_some() { return Err("input_handoff_pending".into()); }','''        if self.handoff_pause.is_some()
            && !(self.cfg.c3_goal&&Self::c3_answer_overlay_wire(c)&&self.c3_annotation_lane_current(true)) {
            return Err("input_handoff_pending".into());
        }''')
    # A malformed or merely presentation-only batch must not cancel an
    # already prepared replacement C handoff. It is denied by the pause
    # gate while that native transaction is pending; physical/mixed batches
    # retain the old exact cancellation behavior.
    s=once(s,'''                if self.c3_handoff_new_pending.is_some(){self.c3_cancel_new("resume_new_activate")?;}
                self.queue.extend(c.cmds.iter().cloned());''',
        '''                if self.c3_handoff_new_pending.is_some()
                    &&!(self.cfg.c3_goal&&!c.cmds.is_empty()&&c.cmds.iter().all(Self::c3_answer_overlay_wire)){
                    self.c3_cancel_new("resume_new_activate")?;
                }
                self.queue.extend(c.cmds.iter().cloned());''')
    s=once(s,'        // Legacy drawings post no OS input: Guide mode may draw.', '''        if self.cfg.c3_goal&&c.line.starts_with("answer_overlay "){
            return self.run_c3_answer_overlay(c);
        }
        if self.cfg.c3_goal&&crate::c3_annotation::is_annotation(&c.line){
            return self.run_c3_annotation(c,false,None);
        }
        // Legacy drawings post no OS input: Guide mode may draw.''')
    s=s.replace('if let Some(e)=self.native_effects.as_mut(){e.frame_lost();}', 'self.c3_answer_frames.clear();if let Some(e)=self.native_effects.as_mut(){e.frame_lost();}')
    return s

def prepare_c3_annotation(stage:Path):
    c=stage/'clients/core'
    p=c/'src/session.rs';p.write_text(core(p.read_text()))
    p=c/'src/lib.rs';p.write_text(once(p.read_text(),'pub mod session;','pub mod session;\npub mod c3_annotation;'))
    p=c/'Cargo.toml'
    s=p.read_text();s=once(s,'[dev-dependencies]\n# Test only: the key alias table here must match the Rust brain\'s\n# (`key_aliases_match_the_brain` in src/lines.rs). Not linked into the clients.\nfreefall-lines.workspace = true','freefall-lines.workspace = true')
    p.write_text(s)
    src=Path(__file__).parent
    (c/'src/c3_annotation.rs').write_text((src/'c3_annotation_core.rs').read_text())
    l=stage/'clients/linux'
    p=l/'src/lib.rs';p.write_text(once(p.read_text(),'mod c3_x11_mark;','mod c3_x11_mark;\n#[cfg(target_os="linux")]\nmod c3_text_raster;'))
    (l/'src/c3_text_raster.rs').write_text((src/'c3_text_raster.rs').read_text())
    # Compile the existing client fixture in the Linux test crate too, so
    # its display-only command can reach the actual X11 backend.
    with (l/'src/lib.rs').open("a") as output:
        output.write("\n#[cfg(test)]\nmod answer_ink_fixture;\n")
    (l/'src/answer_ink_fixture.rs').write_text(
        (src/'test_c3_mark.rs').read_text()+"\n"+(src/'test_answer_xvfb.rs').read_text())
