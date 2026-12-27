//! KouWen native Windows client: use the exact Freefall WGC/WIC/UIA/input
//! library and the same existing authenticated brain, never a second executor.
use freefall_client_core::{fakes, owner, runner::{self, Args, FAKE_TARGET, RunHooks}};
#[cfg(windows)] use freefall_client_core::consent::Gate;
#[cfg(windows)] use freefall_client_core::protocol::Mode;
const CLIENT:&str="freefall-windows/kouwen-0.1";
fn main(){
    let args=match runner::cli_args(){Ok(a)=>a,Err(code)=>std::process::exit(code)};
    std::process::exit(runner::exit_code(run(&args)));
}
fn run(a:&Args)->Result<(),String>{
    if a.fake || a.text.is_none(){
        let backends=fakes::backends(a.private.as_ref().map(|_|FAKE_TARGET)).0;
        let mut hooks=RunHooks::fake();hooks.owner_token=owner::from_env(&a.brain);
        let mut check=a.clone();check.fake=true;
        return runner::run_with_output(CLIENT,&check,backends,hooks,|line|println!("{line}"));
    }
    real(a)
}
#[cfg(windows)]
fn real(a:&Args)->Result<(),String>{
    let owner_token=owner::from_env(&a.brain).ok_or("KouWen native client requires its existing owner brain")?;
    if a.mode==Mode::Drive{return Err("Windows Drive must be connected to the real application consent flow".into())}
    use freefall_windows::win;
    win::init()?;
    let target=a.private.as_deref().map(win::find_target).transpose()?;
    let backends=win::backends(target,a.mode==Mode::Background)?;
    let monitor=win::monitor::Monitor::start()?;
    let disclosure=freefall_windows::disclosure(a).replacen("Freefall is sharing","KouWen is sharing",1);
    let hooks=RunHooks{target:target.unwrap_or(FAKE_TARGET),user_events:Box::new(move||monitor.drain()),
      consent:Some(Gate::terminal(a.yes).sharing(disclosure)),owner_token:Some(owner_token)};
    runner::run_with_output(CLIENT,a,backends,hooks,|line|println!("{line}"))
}
#[cfg(not(windows))]
fn real(_:&Args)->Result<(),String>{Err("KouWen Windows native worker must run in the actual Windows desktop session".into())}
