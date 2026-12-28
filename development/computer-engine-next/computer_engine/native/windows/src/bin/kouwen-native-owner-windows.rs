//! The one private inherited-pipe entry point used by OwnerGeneration.
fn main(){
    if std::env::args().skip(1).collect::<Vec<_>>()!=["--owner-pipe"]{
        eprintln!("private native owner requires --owner-pipe");std::process::exit(2);
    }
    #[cfg(windows)]
    if let Err(why)=kouwen_windows_native::owner_pipe::inherited_stdio(){
        eprintln!("{why}");std::process::exit(1);
    }
    #[cfg(not(windows))]
    { eprintln!("Windows native owner requires an actual Windows host");std::process::exit(2); }
}
