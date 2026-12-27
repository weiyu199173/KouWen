"""Select the native backend of the existing user-selected Linux session."""
def native_linux_platform(env):
    kind=env.get("XDG_SESSION_TYPE", "").lower()
    if kind=="wayland":return "wayland" if env.get("WAYLAND_DISPLAY") else None
    if kind=="x11":return "x11" if env.get("DISPLAY") else None
    # Older sessions without the type still report their actual display.
    if not kind:
        if env.get("WAYLAND_DISPLAY"):return "wayland"
        if env.get("DISPLAY"):return "x11"
    return None
