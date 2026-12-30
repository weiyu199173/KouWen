#[test]
#[ignore="dedicated Xvfb only"]
fn isolated_xvfb_answer_queue_real_pixels_without_task(){
    use x11rb::{connection::Connection,protocol::xproto::{ConnectionExt,ImageFormat}};
    assert_eq!(std::env::var("KOUWEN_ANNOTATION_ISOLATED_XVFB").as_deref(),Ok("yes"));
    assert_eq!(std::env::var("DISPLAY").as_deref(),Ok(":184"));
    let (x,screen)=x11rb::connect(None).unwrap();
    let root=x.setup().roots[screen].root;
    let pixels=||x.get_image(ImageFormat::Z_PIXMAP,root,0,0,640,400,u32::MAX)
        .unwrap().reply().unwrap().data;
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
    f.c.stop_owner().unwrap();
    assert!(pixels()==bg);
}
