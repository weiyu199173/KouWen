
#[cfg(test)]
mod isolated_input {
    use super::*;
    use freefall_client_core::plan::Mapping;

    fn isolated() -> XTestInput {
        assert_eq!(std::env::var("KOUWEN_ANNOTATION_ISOLATED_XVFB").as_deref(), Ok("yes"));
        assert_eq!(std::env::var("DISPLAY").as_deref(), Ok(":184"));
        let mut input = XTestInput::new(X11::connect().unwrap()).unwrap();
        input.enable_owner_c2_focus(&"x".repeat(64));
        assert!(input.enable_owner_c3_pointer());
        input
    }

    #[test]
    #[ignore = "isolated Xvfb only"]
    fn measured_motion() {
        let mut input = isolated();
        for (region,frame) in [([0.,0.,1440.,900.],[1280,800]),
                               ([80.,50.,1024.,640.],[1024,640]),
                               ([75.,50.,1280.,800.],[720,450])] {
            let map=Mapping{region,frame};
            let mut worst=0;
            for i in 0..=20 {
                let grid=[i*50,1000-i*50];
                let px=|a:usize| (grid[a]*frame[a]/1000).min(frame[a]-1) as i64;
                let (x,y)=map.to_global(px(0),px(1)).unwrap();
                input.post(&[PlannedEvent::MouseMove{x,y}], Mode::Drive,None).unwrap();
                let q=input.x.conn.query_pointer(input.x.root).unwrap().reply().unwrap();
                assert_eq!((q.root_x,q.root_y),(x.floor() as i16,y.floor() as i16));
                for (a,actual) in [q.root_x,q.root_y].into_iter().enumerate() {
                    let target=region[a] as i32+(grid[a] as i32*region[a+2] as i32/1000).min(region[a+2] as i32-1);
                    worst=worst.max((target-i32::from(actual)).abs());
                }
            }
            eprintln!("frame={frame:?} maximum axis error={worst}");
            assert!(worst<=1);
        }
    }
}
