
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
    #[test]
    #[ignore = "isolated GTK fixture only"]
    fn measured_keys() {
        use freefall_client_core::{lines::Button::Left,protocol::NativeC2Focus};
        let mut input=isolated();
        assert!(input.owner_c2_focus_supported());
        assert!(input.enable_owner_c3_key_nav(&"x".repeat(64)));
        let bounds=[0.,0.,1440.,900.];
        let click=[190,30];
        input.post(&[PlannedEvent::MouseMove{x:190.,y:30.},PlannedEvent::MouseDown{button:Left},
                    PlannedEvent::MouseUp{button:Left}],Mode::Drive,None).unwrap();
        std::thread::sleep(std::time::Duration::from_millis(150));
        {
            assert!(input.c2_window(bounds,click).is_some(),"window");
            let s=input.owner_c2_focus(bounds,click).expect("ordinary receipt");
            let proof=NativeC2Focus{v:1,frame_seq:1,capture_epoch:1,layout_revision:1,
                target_signature:"a".repeat(64),clock_ref:format!("linux-monotonic:{}","b".repeat(64)),
                observed_mono_ns:s.observed_mono_ns,token:s.token,editable:true,navigation:s.navigation,rect:s.rect};
            assert!(input.owner_c2_arm_focus(bounds,click,&proof));
            input.post(&[PlannedEvent::Unicode{text:"test".into()}],Mode::Drive,None).unwrap();
            std::thread::sleep(std::time::Duration::from_millis(100));
            let before=input.c2_window(bounds,click).unwrap();
            let point=[600,400];
            input.post(&[PlannedEvent::MouseMove{x:600.,y:400.},PlannedEvent::MouseDown{button:Left},
                        PlannedEvent::MouseUp{button:Left}],Mode::Drive,None).unwrap();
            std::thread::sleep(std::time::Duration::from_millis(150));
            assert_ne!(input.c2_window(bounds,point).unwrap().pid,before.pid);
            assert!(!input.owner_c2_arm_focus(bounds,click,&proof));
            let d=input.owner_c3_field_sample(bounds,point).document.expect("document receipt");
            let doc=freefall_client_core::protocol::NativeC3DocumentFocus{
                v:1,frame_seq:2,capture_epoch:1,layout_revision:1,target_signature:proof.target_signature,
                clock_ref:proof.clock_ref,observed_mono_ns:d.observed_mono_ns,token:d.token,rect:d.rect,
                kind:"document_editable".into(),multiline:true};
            assert!(input.owner_c3_arm_document(bounds,point,&doc));
            input.post(&[PlannedEvent::KeyDown{key:"return".into()},PlannedEvent::KeyUp{key:"return".into()}],Mode::Drive,None).unwrap();
            std::thread::sleep(std::time::Duration::from_millis(100));
            assert!(!input.release_unknown && input.held.is_empty());
        }
    }
    #[test]
    #[ignore="isolated Xvfb GTK calibration only, no model"]
    fn measured_target_jpeg() {
        use freefall_client_core::lines::Button::Left;
        use std::{io::Write,process::{Command,Stdio}};
        let mut input=isolated();
        let mut capture=X11Capture::new(X11::connect().unwrap(),None).unwrap()
            .with_owner_profile(Some(crate::owner_pixels::OwnerFrameProfile::Light));
        let region=capture.display_bounds(1).unwrap();
        assert_eq!(region,[0.,0.,1440.,900.]);
        let plan=CapturePlan{region,keep:None,windows:None,hide:vec![],target_pid:None,hide_password_managers:true};
        let frame=capture.grab(1,&plan).unwrap();
        let mut child=Command::new("python3").args(["-B","-c",include_str!("target_centroid.py")])
            .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().unwrap();
        child.stdin.take().unwrap().write_all(&frame.jpeg).unwrap();
        let reply=child.wait_with_output().unwrap();
        assert!(reply.status.success());
        let coords:Vec<i64>=std::str::from_utf8(&reply.stdout).unwrap().split_whitespace()
            .map(|s|s.parse().unwrap()).collect();
        let map=Mapping{region,frame:[frame.width,frame.height]};
        let (x,y)=map.to_global(coords[2],coords[3]).unwrap();
        assert!((x-1132.).abs()<4. && (y-618.).abs()<4.);
        input.post(&[PlannedEvent::MouseMove{x,y},PlannedEvent::MouseDown{button:Left},
                    PlannedEvent::MouseUp{button:Left}],Mode::Drive,None).unwrap();
        let q=input.x.conn.query_pointer(input.x.root).unwrap().reply().unwrap();
        eprintln!("jpeg={:?} grid+parsed={coords:?} actual={:?}",map.frame,(q.root_x,q.root_y));
        assert!((q.root_x-1132).abs()<=2 && (q.root_y-618).abs()<=2);
    }
}
