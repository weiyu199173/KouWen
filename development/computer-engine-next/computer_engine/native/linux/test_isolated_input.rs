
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
        // An actual covering synthetic input window on this private display.
        // Bare X root is intentionally not a usable C3 input target.
        use x11rb::{protocol::xproto::{CreateWindowAux,WindowClass},wrapper::ConnectionExt as _};
        let root=input.x.root;let win=input.x.conn.generate_id().unwrap();
        let sc=input.x.conn.setup().roots.iter().find(|s|s.root==root).unwrap();
        input.x.conn.create_window(sc.root_depth,win,root,0,0,sc.width_in_pixels,sc.height_in_pixels,0,
            WindowClass::INPUT_OUTPUT,sc.root_visual,&CreateWindowAux::new().override_redirect(1)
            .background_pixel(sc.white_pixel)).unwrap().check().unwrap();
        input.x.conn.map_window(win).unwrap().check().unwrap();input.x.conn.sync().unwrap();
        for (region,frame) in [([0.,0.,1440.,900.],[1280,800]),
                               ([80.,50.,1024.,640.],[1024,640]),
                               ([75.,50.,1280.,800.],[720,450])] {
            let map=Mapping{region,frame};
            let mut worst=0;
            for i in 0..=20 {
                let grid=[i*50,1000-i*50];
                let px=[(grid[0]*frame[0]/1000).min(frame[0]-1) as i64,
                        (grid[1]*frame[1]/1000).min(frame[1]-1) as i64];
                // Current model emits the actual two JPEG pixel coordinates.
                // Native receives that canonical line and maps only once.
                let cmd=freefall_client_core::lines::parse(&format!("move {} {}",px[0],px[1])).unwrap();
                let events=freefall_client_core::plan::plan(&cmd,&map).unwrap();
                input.post(&events,Mode::Drive,None).unwrap();
                let q=input.x.conn.query_pointer(input.x.root).unwrap().reply().unwrap();
                let (x,y)=map.to_global(px[0],px[1]).unwrap();
                assert_eq!((q.root_x,q.root_y),(x.floor() as i16,y.floor() as i16));
                for (a,actual) in [q.root_x,q.root_y].into_iter().enumerate() {
                    let target=(region[a]+(px[a] as f64+0.5)*region[a+2]/f64::from(frame[a])).floor() as i32;
                    worst=worst.max((target-i32::from(actual)).abs());
                }
            }
            eprintln!("JPEG pixel frame={frame:?} maximum axis error={worst}");
            assert_eq!(worst,0);
        }
        input.x.conn.destroy_window(win).unwrap().check().unwrap();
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
        use std::{io::Write,process::{Command,Stdio}};
        let mut input=isolated();
        // Dedicated real X window, not a user app or prearranged desktop.
        use x11rb::{protocol::{Event,xproto::{CreateWindowAux,WindowClass,EventMask}},wrapper::ConnectionExt as _};
        let conn=&input.x.conn;let root=input.x.root;
        let target=conn.generate_id().unwrap();
        let screen=conn.setup().roots.iter().find(|s|s.root==root).unwrap();
        let magenta=conn.alloc_color(screen.default_colormap,65535,0,65535).unwrap().reply().unwrap().pixel;
        conn.create_window(screen.root_depth,target,root,1115,601,34,34,0,WindowClass::INPUT_OUTPUT,
            screen.root_visual,&CreateWindowAux::new().override_redirect(1).background_pixel(magenta)
            .event_mask(EventMask::BUTTON_PRESS|EventMask::BUTTON_RELEASE)).unwrap().check().unwrap();
        conn.map_window(target).unwrap().check().unwrap();conn.sync().unwrap();
        while conn.poll_for_event().unwrap().is_some(){}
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
        let lines:Vec<&str>=std::str::from_utf8(&reply.stdout).unwrap().lines().collect();
        assert_eq!(lines.len(),3);
        let map=Mapping{region,frame:[frame.width,frame.height]};
        for line in &lines[..2]{
            let parsed=freefall_client_core::lines::parse(line).unwrap();
            let events=freefall_client_core::plan::plan(&parsed,&map).unwrap();
            let PlannedEvent::MouseMove{x,y}=events[0]else{panic!("canonical pointer command")};
            assert!((x-1132.).abs()<4. && (y-618.).abs()<4.);
            input.post(&events,Mode::Drive,None).unwrap();
            let q=input.x.conn.query_pointer(input.x.root).unwrap().reply().unwrap();
            eprintln!("jpeg={:?} wire={line} actual={:?}",map.frame,(q.root_x,q.root_y));
            assert!((q.root_x-1132).abs()<=2 && (q.root_y-618).abs()<=2);
            input.x.conn.sync().unwrap();
            let mut delivered=false;
            while let Some(event)=input.x.conn.poll_for_event().unwrap(){
                if let Event::ButtonPress(b)=event{assert_eq!(b.event,target);delivered=true;}
            }
            assert!(delivered,"actual synthetic target received no pointer click");
        }
        // Same exact model-pixel centre/radius, actual native XShape renderer.
        use freefall_client_core::session::NativeEffects;
        let words:Vec<_>=lines[2].split_whitespace().collect();assert_eq!(words[0],"circle");
        let x:i64=words[1].parse().unwrap();let y:i64=words[2].parse().unwrap();let radius:i64=words[3].parse().unwrap();
        let mut mark=crate::c3_x11_mark::X11Mark::connect().unwrap();
        mark.frame(1,&plan,[frame.width,frame.height]);
        let receipt=mark.c3_circle(1,[x,y],radius).unwrap();
        assert!(receipt.mapped&&receipt.input_passthrough);
        let g=receipt.geometry.unwrap();
        assert!((f64::from(g[0])+f64::from(g[2])/2.-1132.).abs()<4.);
        assert!((f64::from(g[1])+f64::from(g[3])/2.-618.).abs()<4.);
        eprintln!("circle wire={} native box={g:?}",lines[2]);mark.stop();
        input.x.conn.destroy_window(target).unwrap().check().unwrap();
    }
}
