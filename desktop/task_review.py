"""Public, content-free status projection for one already-selected local Host."""

_RECEIPT_EVIDENCE = {
    "calculator": "native-calculator-display",
    "editor_draft": "native-editor-readback",
}
_ACTIVE_PHASES = frozenset(("awaiting_approval", "acting", "stopping"))
_STEPS = frozenset(("opened", "target", "invoked", "submitted", "readback"))
_HERMES_REQUEST_STATES = frozenset((
    "not_waiting", "waiting", "receiving", "withdrawn", "withdrawn_ended",
    "not_delivered", "delivery_unknown", "text_only",
))


def _receipt_status(receipt):
    if receipt is None:
        return "none"
    status = receipt.get("status")
    if status == "verified":
        evidence = _RECEIPT_EVIDENCE.get(receipt.get("taskKind"))
        if (evidence is not None and receipt.get("evidence") == evidence
                or receipt.get("taskKind") == "editor_draft" and receipt.get("app") == "X11OwnedDraft"
                and receipt.get("evidence") == "owned-x11-pixel-readback"):
            return "verified"
    elif status == "stopped" and receipt.get("stopConfirmed") is True:
        return "stopped"
    elif status in ("not-started", "unavailable"):
        return status
    return "unknown"


def project_task_review(phase, kind, receipt, step, *, hermes_enabled, hermes_request_state):
    """Missing evidence stays missing. The projection contains no IDs or user content."""
    active = phase in _ACTIVE_PHASES and kind in _RECEIPT_EVIDENCE
    return {
        "schema": 1,
        "local": phase if active else "none",
        "operation": kind if active else None,
        "step": step if active and phase == "acting" and step in _STEPS else None,
        "receipt": "none" if active else _receipt_status(receipt),
        "hermes": ("disabled" if not hermes_enabled else hermes_request_state
                   if hermes_request_state in _HERMES_REQUEST_STATES else "delivery_unknown"),
    }
