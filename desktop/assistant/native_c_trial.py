"""Private installed C1 selection; never a renderer/model/user-content flag.

This is only an opt-in software/test selector. The selected scope, original
native Gate, OS permissions, and the original engine action budget are
independently required before physical input.
"""
C_TRIAL_KEYBOARD_SCROLL="keyboard-scroll-once"
C_TRIAL_VOICE_KEYBOARD_SCROLL="voice-keyboard-scroll-once"
C_TRIAL_VOICE_KEYBOARD_MULTIACTION="voice-keyboard-multiaction-c2"
C_TRIAL_GOAL_CONTINUOUS="voice-keyboard-goal-c3"
C3_ACTION_PROFILE="c3-goal-v2-nav"
C3_GOAL_MAX_ACTIONS=1024
C3_GOAL_MAX_SECONDS=7200
C_TRIALS=(C_TRIAL_KEYBOARD_SCROLL,C_TRIAL_VOICE_KEYBOARD_SCROLL,C_TRIAL_VOICE_KEYBOARD_MULTIACTION,C_TRIAL_GOAL_CONTINUOUS)


def goal_budget_valid(trial,actions,seconds):
    if trial!=C_TRIAL_GOAL_CONTINUOUS:return actions is None and seconds is None
    return (type(actions) is int and 4<=actions<=1024 and actions%4==0
            and type(seconds) is int and 30<=seconds<=7200)


def native_focus_trial(trial):
    return trial in (C_TRIAL_VOICE_KEYBOARD_MULTIACTION,C_TRIAL_GOAL_CONTINUOUS)


def voice_control_trial(trial):
    return native_focus_trial(trial)

def native_review_matches(trial,review):
    if type(review) is not dict:return False
    if trial==C_TRIAL_GOAL_CONTINUOUS:
        return review.get("action_profile")==C3_ACTION_PROFILE and "c2_focus" not in review
    if trial==C_TRIAL_VOICE_KEYBOARD_MULTIACTION:
        return review.get("c2_focus") is True and "action_profile" not in review
    return "action_profile" not in review and "c2_focus" not in review



def valid_c_trial(value):
    return value is None or type(value) is str and value in C_TRIALS


def c_trial_source_allowed(trial,source):
    """The exact installed trial, not content-based routing or a new grant."""
    if type(trial) is not str or type(source) is not str:return False
    return (trial==C_TRIAL_KEYBOARD_SCROLL and source=="text"
            or trial in (C_TRIAL_VOICE_KEYBOARD_SCROLL,C_TRIAL_VOICE_KEYBOARD_MULTIACTION,C_TRIAL_GOAL_CONTINUOUS) and source in ("text","voice"))


def direct_input_matches(c_trial,screen,input_range,target_signature,target_label):
    if not valid_c_trial(c_trial):return False
    if c_trial is None:return input_range=="none"
    import re
    return (screen==input_range=="selected-display"
            and type(target_signature) is str and re.fullmatch("[0-9a-f]{64}",target_signature) is not None
            and type(target_label) is str and bool(target_label.strip()) and target_label.isprintable()
            and len(target_label.encode())<=120)
