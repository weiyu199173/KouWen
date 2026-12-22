"""One save in the repo-owned visual records trial, not an OS action API."""


from desktop.qa.linux_record_target import RecordRouteLost


class SaveUnknown(RuntimeError):
    """Do not repeat this row or start the next one."""


def verify_single_save(row, count_before, *, click_save, visible_ack, reopened_view):
    """Return whether the immediate ack was seen, only after independently verified UI readback."""
    try:
        click_save()
    except RecordRouteLost:
        # Routing was rejected before the first input, so no save was attempted.
        raise
    except Exception:
        # The press may have arrived without a confirmed release. Do not continue.
        raise SaveUnknown("Save outcome unknown: input delivery; ack=unavailable; no retry") from None
    try:
        acknowledged = visible_ack() == "RECORD SAVED"
    except Exception:
        acknowledged = False
    ack = "observed" if acknowledged else "missing"
    try:
        actual = reopened_view()
    except Exception:
        raise SaveUnknown(f"Save outcome unknown: restart/readback failed; ack={ack}; no retry") from None
    if actual != ("RECORD LOADED", f"ROWS {count_before + 1:03d}", row):
        raise SaveUnknown(f"Save outcome unknown: reopened record mismatch; ack={ack}; no retry")
    return acknowledged
