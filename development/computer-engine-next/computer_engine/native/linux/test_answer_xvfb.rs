#[test]
#[ignore="dedicated Xvfb only"]
fn isolated_xvfb_answer_queue_real_pixels_without_task(){
    use x11rb::{connection::Connection,protocol::{Event,shape::{self,ConnectionExt as _},xtest::ConnectionExt as _,
        xproto::{self,ConnectionExt,CreateWindowAux,EventMask,ImageFormat,InputFocus,KeyButMask,WindowClass}},
        wrapper::ConnectionExt as _};
    assert_eq!(std::env::var("KOUWEN_ANNOTATION_ISOLATED_XVFB").as_deref(),Ok("yes"));
    assert_eq!(std::env::var("DISPLAY").as_deref(),Ok(":184"));
    let (x,screen)=x11rb::connect(None).unwrap();
    let root=x.setup().roots[screen].root;
    let pixels=||x.get_image(ImageFormat::Z_PIXMAP,root,0,0,640,400,u32::MAX)
        .unwrap().reply().unwrap().data;
    // A genuine focused underlying input window. The X server, not an
    // application focus mock or overlay metadata, decides event delivery.
    let win=x.generate_id().unwrap();
    let screen_info=&x.setup().roots[screen];
    x.create_window(screen_info.root_depth,win,root,0,0,640,400,0,WindowClass::INPUT_OUTPUT,
        screen_info.root_visual,&CreateWindowAux::new().background_pixel(screen_info.white_pixel)
        .event_mask(EventMask::KEY_PRESS|EventMask::KEY_RELEASE|EventMask::BUTTON_PRESS|
                    EventMask::BUTTON_RELEASE|EventMask::FOCUS_CHANGE)).unwrap().check().unwrap();
    x.map_window(win).unwrap().check().unwrap();
    x.set_input_focus(InputFocus::PARENT,win,x11rb::CURRENT_TIME).unwrap().check().unwrap();
    x.sync().unwrap();
    assert_eq!(x.get_input_focus().unwrap().reply().unwrap().focus,win);
    while x.poll_for_event().unwrap().is_some(){}
    let bg=pixels();
    let mut f=Fixture::new(true,true);
    f.c.set_native_effects(Box::new(crate::c3_x11_mark::X11Mark::connect().unwrap()));
    assert!(f.c.capture_once().unwrap());
    let seq=f.c.native_frame_seq().unwrap();
    let mark_windows=||x.query_tree(root).unwrap().reply().unwrap().children.into_iter()
        .filter(|w|*w!=win&&x.get_window_attributes(*w).unwrap().reply().unwrap().override_redirect)
        .collect::<Vec<_>>();
    let result=|f:&mut Fixture|loop{let m=recv(&mut f.b);if m["type"]=="computer.command.results"{break m["data"]["results"][0].clone()}};
    send(&mut f.b,"computer.commands",json!({"cmds":[{"cmd_id":"mark","line":"circle 450 290 20","seq":seq,"frame_seq":seq,"mode":"drive"}]}));
    f.c.pump(T).unwrap();let circle=result(&mut f);assert_eq!(circle["ok"],true,"{circle:?}");
    let marks=mark_windows();assert_eq!(marks.len(),1);let independent=marks[0];
    send(&mut f.b,"task.updated",json!({"task_id":1,"state":"done","title":"fixture"}));
    f.c.pump(T).unwrap();
    // Rolling original authenticated capture/renderer at normal 4fps.
    // The 16-entry physical history is now evicted; source is still <8s.
    for _ in 0..17{
        std::thread::sleep(std::time::Duration::from_millis(250));
        assert!(f.c.capture_once().unwrap());
    }
    let answer=|f:&mut Fixture,number:&str,lines:Vec<&str>|{
        let id=format!("answer_{}",number.repeat(32));
        let line=format!("answer_overlay {}",json!(lines));
        send(&mut f.b,"computer.commands",json!({"cmds":[{"cmd_id":id,"line":line,"seq":seq,"frame_seq":seq,"mode":"drive"}]}));
        f.c.pump(T).unwrap();let r=result(f);assert_eq!(r["ok"],true,"{r:?}");r
    };
    // Deliberately overlapping model anchors. Actual raster geometry must
    // space the two text rows without moving the independent C circle.
    let r=answer(&mut f,"1",vec![r#"text18 100 100 "解：x² = 4""#,r#"text24 100 103 "x = ±2""#]);
    assert_eq!(r["observed"]["kouwen_c3_answer_overlay"].as_array().unwrap().len(),2);
    let text_windows=||mark_windows().into_iter().filter(|w|*w!=independent).collect::<Vec<_>>();
    let old=text_windows();assert_eq!(old.len(),2);
    let geometries=|ws:&[u32]|ws.iter().map(|w|x.get_geometry(*w).unwrap().reply().unwrap()).collect::<Vec<_>>();
    let geom=geometries(&old);
    assert_eq!(geom[0].x,geom[1].x);
    assert!(i32::from(geom[1].y)>=i32::from(geom[0].y)+i32::from(geom[0].height)+4);
    // Default ordinary new answer must replace exactly prior A surfaces,
    // not the independent C circle.
    answer(&mut f,"2",vec![r#"text18 100 100 "New answer""#]);
    let replaced=text_windows();assert_eq!(replaced.len(),1);
    assert!(old.iter().all(|w|!mark_windows().contains(w)));
    assert!(mark_windows().contains(&independent));
    // Explicit retain adds a non-overlapping new answer and keeps the last.
    let retained=answer(&mut f,"3",vec!["retain",r#"text18 100 100 "Retained answer""#]);
    assert_eq!(retained["observed"]["kouwen_c3_answer_overlay"].as_array().unwrap().len(),1);
    let both=text_windows();assert_eq!(both.len(),2);assert!(both.contains(&replaced[0]));
    assert!(mark_windows().contains(&independent));
    let geom=geometries(&both);
    assert!(i32::from(geom[1].y)>=i32::from(geom[0].y)+i32::from(geom[0].height)+4);
    assert!(f.h.posted.borrow().is_empty());
    assert!(pixels()!=bg);
    assert_eq!(x.get_input_focus().unwrap().reply().unwrap().focus,win);
    // While the mapped ink is visible, send real Ctrl+L through XTest on
    // the isolated display. Resolve actual keycodes from its keymap.
    let min=x.setup().min_keycode;let max=x.setup().max_keycode;
    let map=x.get_keyboard_mapping(min,max-min+1).unwrap().reply().unwrap();
    let key=|sym:u32|{
        let i=map.keysyms.chunks_exact(usize::from(map.keysyms_per_keycode))
            .position(|row|row.contains(&sym)).expect("fixture X keymap");
        min+u8::try_from(i).unwrap()
    };
    let ctrl=key(0xffe3);let l=key(0x006c);
    for (kind,code) in [(xproto::KEY_PRESS_EVENT,ctrl),(xproto::KEY_PRESS_EVENT,l),
                        (xproto::KEY_RELEASE_EVENT,l),(xproto::KEY_RELEASE_EVENT,ctrl)]{
        x.xtest_fake_input(kind,code,0,root,0,0,0).unwrap().check().unwrap();
    }
    x.sync().unwrap();
    let mut delivered=false;
    while let Some(event)=x.poll_for_event().unwrap(){
        match event{
            Event::KeyPress(k) if k.detail==l=>{
                assert_eq!(k.event,win);
                assert!(k.state.contains(KeyButMask::CONTROL));
                delivered=true;
            },
            Event::FocusOut(_)=>panic!("ink stole underlying keyboard focus"),
            _=>{},
        }
    }
    assert!(delivered,"underlying focused window did not receive actual Ctrl+L");
    assert!(pixels()!=bg,"ink disappeared before key delivery");
    // Additionally hit a real painted overlay outline pixel. Its empty
    // XShape input region must send the real click to the underlying window.
    let overlay=x.query_tree(root).unwrap().reply().unwrap().children.into_iter()
        .filter(|w|*w!=win).find(|w|{
            let g=x.get_geometry(*w).unwrap().reply().unwrap();
            g.x>=0&&g.y>=0&&g.x<640&&g.y<400
                &&x.get_window_attributes(*w).unwrap().reply().unwrap().override_redirect
                &&!x.shape_get_rectangles(*w,shape::SK::BOUNDING).unwrap().reply().unwrap().rectangles.is_empty()
        }).expect("mapped native ink window");
    let g=x.get_geometry(overlay).unwrap().reply().unwrap();
    let r=x.shape_get_rectangles(overlay,shape::SK::BOUNDING).unwrap().reply().unwrap().rectangles[0];
    assert!(x.shape_get_rectangles(overlay,shape::SK::INPUT).unwrap().reply().unwrap().rectangles.is_empty());
    let px=g.x+r.x;let py=g.y+r.y;
    x.xtest_fake_input(xproto::MOTION_NOTIFY_EVENT,0,0,root,px,py,0).unwrap().check().unwrap();
    x.xtest_fake_input(xproto::BUTTON_PRESS_EVENT,1,0,root,0,0,0).unwrap().check().unwrap();
    x.xtest_fake_input(xproto::BUTTON_RELEASE_EVENT,1,0,root,0,0,0).unwrap().check().unwrap();
    x.sync().unwrap();
    let mut clicked=false;
    while let Some(event)=x.poll_for_event().unwrap(){
        if let Event::ButtonPress(b)=event{
            assert_eq!(b.event,win);assert_eq!((b.root_x,b.root_y),(px,py));clicked=true;
        }
    }
    assert!(clicked,"actual painted overlay pixel intercepted click");
    assert_eq!(x.get_input_focus().unwrap().reply().unwrap().focus,win);
    answer(&mut f,"4",vec!["clear",r#"text18 100 100 "Explicit clear""#]);
    assert_eq!(mark_windows().len(),1);
    assert!(!mark_windows().contains(&independent));
    f.c.stop_owner().unwrap();
    assert!(pixels()==bg);
    assert_eq!(x.get_input_focus().unwrap().reply().unwrap().focus,win);
    x.destroy_window(win).unwrap().check().unwrap();
}
