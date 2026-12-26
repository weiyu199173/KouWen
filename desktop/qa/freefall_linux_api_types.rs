//! Compile-only boundary check against the actual pinned Freefall Linux crate.
//!
//! No executable, FD-taking entry point, renderer, frame publication, source
//! factory or permission. Types alone cannot prove window ownership, source
//! time, a new frame, or completed teardown. Intentionally fails to compile if
//! a future upstream changes the examined API or raw metadata shape; review
//! that change before connecting it to the existing private BoundScreen.
#![allow(dead_code)]

use freefall_linux::frames::RawFrame;
use freefall_linux::pixels::PixelFormat;
use freefall_linux::portal::{Stream, validate_private_source};
use freefall_linux::portal_dbus::FrameSource;
use freefall_linux::pw::PipeWireFrames;
use std::time::Duration;
use zbus::zvariant::OwnedFd;

// The inherited restricted FD + exact WINDOW serial route is the reusable
// device entry point, not Portal::start/real_backends (restore/monitor) or an
// external Freefall Brain/CLI. No code calls this function pointer.
const START: fn(OwnedFd, &Stream, bool) -> Result<PipeWireFrames, String> =
    PipeWireFrames::start;
const VALIDATE_WINDOW: fn(&Stream) -> Result<(), String> = validate_private_source;
const LATEST_SIZE: fn(&PipeWireFrames) -> Result<Option<[u32; 2]>, String> =
    <PipeWireFrames as FrameSource>::latest_size;
const WAIT_FRAME: fn(&PipeWireFrames, Duration) -> Result<RawFrame, String> =
    <PipeWireFrames as FrameSource>::wait_frame;

// Exhaustive destructuring is deliberate. Portal Stream has source type and
// serial, but not a verified process/window owner. RawFrame has only pixels
// and layout, not source timestamp or sequence; admitting it as a new
// HOST_MONOTONIC Frame would manufacture evidence. No frame is exported.
fn stream_fields(stream: &Stream) {
    let Stream { node, position, size, source_type, serial } = stream;
    let _: (&u32, &Option<[i32; 2]>, &Option<[i32; 2]>, &Option<u32>, &Option<u64>) =
        (node, position, size, source_type, serial);
}

fn frame_fields(frame: &RawFrame) {
    let RawFrame { width, height, stride, format, data } = frame;
    let _: (&u32, &u32, &usize, &PixelFormat, &Vec<u8>) =
        (width, height, stride, format, data);
}
