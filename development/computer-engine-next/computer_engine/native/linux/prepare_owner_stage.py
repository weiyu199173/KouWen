"""Isolated Linux persistent owner stage from exact locked upstream and common native hooks."""
from pathlib import Path
import sys,shutil,subprocess
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
def once(path,a,b):
 s=path.read_text();assert s.count(a)==1,(path,a);path.write_text(s.replace(a,b,1))
def prepare(dest):
 from computer_engine.native.windows.prepare_owner_stage import prepare as prepare_hooks
 from computer_engine.native.common.patch_owner_client import patch_core
 dest=Path(dest).resolve();prepare_hooks(dest)
 stage=dest/'upstream/freefall'
 patch_core(stage/'clients/core')
 from computer_engine.native.common.patch_gui_client import patch_gui_client
 patch_gui_client(stage/"clients/core")
 from computer_engine.native.common.patch_legacy_guide import patch_legacy_guide
 patch_legacy_guide(stage/"clients/core")
 from computer_engine.native.common.patch_draw_capability import patch_draw_capability
 patch_draw_capability(stage/"clients/core")
 core=stage/'clients/core'
 shutil.copy2(ROOT/'computer_engine/native/common/app_wire.rs',core/'src/app_wire.rs')
 once(core/'src/lib.rs','pub mod backend;','pub mod backend;\npub mod app_wire;')
 once(stage/'clients/core/src/privacy.rs','pub(crate) fn private_display','pub fn private_display')
 linux=stage/'clients/linux'
 once(linux/'src/lib.rs','pub mod monitor;','pub mod monitor;\npub mod owner_runtime;\n#[cfg(target_os="linux")]\npub mod owner_pipe;\n#[cfg(all(target_os="linux",feature="gio-apps"))]\npub mod registered_app;\n#[cfg(all(target_os="linux",feature="gio-apps"))]\npub mod gnome_ink;')
 once(linux/'Cargo.toml','pipewire = ["dep:pipewire"]','pipewire = ["dep:pipewire"]\ngio-apps = []')
 once(linux/'Cargo.toml','freefall-client-core.workspace = true','freefall-client-core.workspace = true\nserde_json.workspace = true\nfreefall-lines.workspace = true')
 once(stage/'clients/Cargo.lock','name = "freefall-linux"\nversion = "0.3.1"\ndependencies = [\n "freefall-client-core",','name = "freefall-linux"\nversion = "0.3.1"\ndependencies = [\n "freefall-client-core",\n "freefall-lines",')
 shutil.copy2(HERE/'owner_runtime.rs',linux/'src/owner_runtime.rs')
 shutil.copy2(HERE/'owner_pipe.rs',linux/'src/owner_pipe.rs')
 shutil.copy2(HERE/'registered_app.rs',linux/'src/registered_app.rs')
 shutil.copy2(HERE/'gnome_ink.rs',linux/'src/gnome_ink.rs')
 once(linux/'src/main.rs','fn main() {','''fn main() {
    #[cfg(target_os="linux")]
    if std::env::args().skip(1).eq(["--owner-pipe".to_owned()]) {
        let effects=None;
        std::process::exit(if freefall_linux::owner_pipe::run_inherited(effects).is_ok(){0}else{1});
    }''')
 once(linux/'src/portal_dbus.rs','            println!(\n                "{}",\n                portal::picker_line(private, remote, token.is_some(), portal::PICKER_TIMEOUT)\n            );','            let line=portal::picker_line(private, remote, token.is_some(), portal::PICKER_TIMEOUT);\n            if std::env::args().skip(1).eq(["--owner-pipe".to_owned()]){eprintln!("{line}");}else{println!("{line}");}')
 once(linux/'src/portal_dbus.rs','            println!("{line}");','            if std::env::args().skip(1).eq(["--owner-pipe".to_owned()]){eprintln!("{line}");}else{println!("{line}");}')
 # Apply only the independently reviewed Linux hunks to isolated sources.
 patch=ROOT/'patches/freefall-native-reviewed.patch'
 subprocess.run(['git','apply','--include=clients/linux/*','--check',str(patch)],cwd=stage,check=True)
 subprocess.run(['git','apply','--include=clients/linux/*',str(patch)],cwd=stage,check=True)
 from computer_engine.native.linux.patch_release_receipt import prepare_release_receipt
 prepare_release_receipt(stage)
 from computer_engine.native.linux.patch_release_wire import prepare_release_wire
 prepare_release_wire(stage)
 from computer_engine.native.linux.patch_owner_pixels import prepare_owner_pixels
 prepare_owner_pixels(stage)
 from computer_engine.native.linux.patch_native_geometry import prepare_native_geometry
 prepare_native_geometry(stage)
 from computer_engine.native.linux.patch_x11_selected_display import prepare_x11_selected_display
 prepare_x11_selected_display(stage)
 from computer_engine.native.linux.patch_portal_pts_diagnostics import prepare_portal_pts_diagnostics
 prepare_portal_pts_diagnostics(stage)
 # The selected-display witness extends the geometry/diagnostic metadata
 # already introduced by the portal PTS diagnostic hook.
 from computer_engine.native.linux.patch_x11_display_witness import prepare_x11_display_witness
 prepare_x11_display_witness(stage)
 from computer_engine.native.linux.patch_direct_review import prepare_direct_review
 prepare_direct_review(stage)
 from computer_engine.native.linux.patch_native_command_clock import prepare_native_command_clock
 prepare_native_command_clock(stage)
 from computer_engine.native.linux.patch_no_screen_owner import prepare_no_screen_owner
 prepare_no_screen_owner(stage)
 from computer_engine.native.linux.patch_native_capture_pacing import prepare_native_capture_pacing
 prepare_native_capture_pacing(stage)
 from computer_engine.native.linux.patch_direct_target_signature import prepare_direct_target_signature
 prepare_direct_target_signature(stage)
 from computer_engine.native.linux.patch_direct_checked_stop import prepare_direct_checked_stop
 prepare_direct_checked_stop(stage)
 from computer_engine.native.linux.patch_direct_connection_hint import prepare_direct_connection_hint
 prepare_direct_connection_hint(stage)
 from computer_engine.native.linux.patch_portal_acceptance_report import prepare_portal_acceptance_report
 prepare_portal_acceptance_report(stage)
 from computer_engine.native.linux.patch_native_inspect import prepare_native_inspect
 prepare_native_inspect(stage)
 from computer_engine.native.linux.patch_c2_focus import prepare_c2_focus
 prepare_c2_focus(stage)
 from computer_engine.native.linux.patch_c2_state import prepare_c2_state
 prepare_c2_state(stage)
 from computer_engine.native.linux.patch_c3_pointer import prepare_c3_pointer
 prepare_c3_pointer(stage)
 from computer_engine.native.linux.patch_c3_handoff_new import prepare_c3_handoff_new
 prepare_c3_handoff_new(stage)
 from computer_engine.native.linux.patch_c3_document import prepare_c3_document
 prepare_c3_document(stage)
 from computer_engine.native.linux.patch_c3_pointer_failure import prepare_c3_pointer_failure
 prepare_c3_pointer_failure(stage)
 from computer_engine.native.linux.patch_c3_x11_mark import prepare_c3_x11_mark
 prepare_c3_x11_mark(stage)
 from computer_engine.native.linux.patch_c3_key_nav import prepare_c3_key_nav
 prepare_c3_key_nav(stage)
 once(core/"src/session.rs",'            if self.native_c3_mark_capable{capabilities.push("kouwen.c3.mark.v1".into());}','            if self.native_c3_mark_capable{capabilities.push("kouwen.c3.mark.v1".into());}\n            capabilities.push("kouwen.c3.first-wire.v2".into());\n            capabilities.push("kouwen.c3.pause.v2".into());\n            capabilities.push("kouwen.c3.suspend.v2".into());\n            capabilities.push("kouwen.c3.voice-gen.v2".into());')
 from computer_engine.native.linux.patch_c3_annotation import prepare_c3_annotation
 prepare_c3_annotation(stage)
 return stage/'clients/Cargo.toml'
if __name__=='__main__':print(prepare(sys.argv[1]))
