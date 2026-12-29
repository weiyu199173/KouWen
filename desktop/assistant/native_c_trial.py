"""Private installed C1 selection; never a renderer/model/user-content flag.

This is only an opt-in software/test selector. The selected scope, original
native Gate, OS permissions, and the original engine action budget are
independently required before physical input.
"""
C_TRIAL_KEYBOARD_SCROLL="keyboard-scroll-once"
C_TRIAL_VOICE_KEYBOARD_SCROLL="voice-keyboard-scroll-once"
C_TRIAL_VOICE_KEYBOARD_MULTIACTION="voice-keyboard-multiaction-c2"
C_TRIALS=(C_TRIAL_KEYBOARD_SCROLL,C_TRIAL_VOICE_KEYBOARD_SCROLL,C_TRIAL_VOICE_KEYBOARD_MULTIACTION)


def valid_c_trial(value):
    return value is None or type(value) is str and value in C_TRIALS


def c_trial_source_allowed(trial,source):
    """The exact installed trial, not content-based routing or a new grant."""
    if type(trial) is not str or type(source) is not str:return False
    return (trial==C_TRIAL_KEYBOARD_SCROLL and source=="text"
            or trial in (C_TRIAL_VOICE_KEYBOARD_SCROLL,C_TRIAL_VOICE_KEYBOARD_MULTIACTION) and source in ("text","voice"))


def direct_input_matches(c_trial,screen,input_range,target_signature,target_label):
    if not valid_c_trial(c_trial):return False
    if c_trial is None:return input_range=="none"
    import re
    return (screen==input_range=="selected-display"
            and type(target_signature) is str and re.fullmatch("[0-9a-f]{64}",target_signature) is not None
            and type(target_label) is str and bool(target_label.strip()) and target_label.isprintable()
            and len(target_label.encode())<=120)
