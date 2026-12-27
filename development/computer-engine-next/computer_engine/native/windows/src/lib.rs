//! Windows native registered application and annotation adapters.
pub mod application;
pub mod ink;
#[cfg(windows)] mod ffi;
#[cfg(feature="owner-effects")] pub mod session_effects;

#[cfg(feature="owner-gui")] pub mod gui_owner;
