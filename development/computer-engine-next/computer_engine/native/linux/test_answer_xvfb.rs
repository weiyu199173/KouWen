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
    send(&mut f.b,"task.updated",json!({"task_id":1,"state":"done","title":"fixture"}));
    f.c.pump(T).unwrap();
    f.c.set_native_effects(Box::new(crate::c3_x11_mark::X11Mark::connect().unwrap()));
    assert!(f.c.capture_once().unwrap());
    let seq=f.c.native_frame_seq().unwrap();
    // Rolling original authenticated capture/renderer at normal 4fps.
    // The 16-entry physical history is now evicted; source is still <8s.
    for _ in 0..17{
        std::thread::sleep(std::time::Duration::from_millis(250));
        assert!(f.c.capture_once().unwrap());
    }
    let id=format!("answer_{}","1".repeat(32));
    let line=format!("answer_overlay {}",json!(["clear",r#"text18 100 100 "解：x² = 4""#,r#"text24 100 160 "x = ±2""#]));
    send(&mut f.b,"computer.commands",json!({"cmds":[{"cmd_id":id,"line":line,"seq":seq,"frame_seq":seq,"mode":"drive"}]}));
    f.c.pump(T).unwrap();
    let result=loop{let m=recv(&mut f.b);if m["type"]=="computer.command.results"{break m["data"]["results"][0].clone()}};
    assert_eq!(result["ok"],true,"{result:?}");
    assert_eq!(result["observed"]["kouwen_c3_answer_overlay"].as_array().unwrap().len(),3);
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
    f.c.stop_owner().unwrap();
    assert!(pixels()==bg);
    assert_eq!(x.get_input_focus().unwrap().reply().unwrap().focus,win);
    x.destroy_window(win).unwrap().check().unwrap();
}
