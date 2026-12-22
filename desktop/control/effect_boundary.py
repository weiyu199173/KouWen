"""Optional local write-ahead receipts; no action arguments or input authority."""


class PendingPreviousInput(RuntimeError):
    """A previous attempt in the same task lacks independent resolution."""


class DispatchReceipt:
    def __init__(self, gate):
        self.reserve = getattr(gate, "reserve", None)
        self.finish = None
        self.reserved = self.started = self.completed = False

    def __enter__(self):
        # A separate COMMIT, before any input writer fence or X server grab.
        self.finish = self.reserve() if self.reserve is not None else None
        self.reserved = self.reserve is None or self.finish is not None
        return self

    def owner_current(self):
        check = getattr(self.finish, "owner_current", None)
        return check is None or check() is True

    @property
    def requires_final_owner(self):
        return callable(getattr(self.finish, "owner_confirm", None))

    def owner_confirm(self):
        check = getattr(self.finish, "owner_confirm", None)
        return check is None or check() is True

    def __exit__(self, *_):
        if self.finish is not None:
            # Only an explicit normal return/sync proves local submission.
            # Neither a returned device call nor changed pixels proves its effect.
            self.finish("submitted" if self.completed else "unknown" if self.started else "not_sent")
