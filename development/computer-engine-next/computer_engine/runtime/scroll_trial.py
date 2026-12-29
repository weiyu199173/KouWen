"""Private owner-generation single-scroll trial choices, not a permission grant."""
KEYBOARD_SCROLL_ONCE="keyboard-scroll-once"
VOICE_KEYBOARD_SCROLL_ONCE="voice-keyboard-scroll-once"
SCROLL_TRIALS=(KEYBOARD_SCROLL_ONCE,VOICE_KEYBOARD_SCROLL_ONCE)


def is_scroll_trial(value):
    return type(value) is str and value in SCROLL_TRIALS


def scroll_trial_source_allowed(trial,source):
    return (is_scroll_trial(trial) and type(source) is str
            and (source=="text" or trial==VOICE_KEYBOARD_SCROLL_ONCE and source=="voice"))
