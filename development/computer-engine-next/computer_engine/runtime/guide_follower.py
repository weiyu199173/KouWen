"""View-thread follower for the one existing native companion surface.

No device, timer, event source, or additional visual surface. The Gtk/WinUI
adapter supplies its original measured center and placement function. Those
functions may defer until the compositor confirms an earlier placement.
"""


class GuideFollower:
    def __init__(self, center, place):
        self.center = center
        self.place = place  # True accepted, False temporarily busy, None unsupported
        self._home = None
        self._seen = None
        self._manual = False

    def manual_begin(self):
        # A real press holds off automatic placement immediately. Only a
        # genuine drag displaces the user's resting spot, not a tap.
        self._manual = True

    def manual_end(self, moved=False, target=None):
        if moved:
            self._home = None
            self._seen = target
        self._manual = False

    @property
    def manual(self):
        return self._manual

    def sync(self, target):
        if self._manual:
            return 'manual'
        if target == self._seen:
            return 'unchanged'
        if target is None:
            if self._home is not None:
                result = self.place(*self._home)
                if result is False: return 'deferred'
            self._home = self._seen = None
            return 'cleared'
        if self._home is None:
            home = self.center()
            if home is None: return 'deferred'
        else: home = self._home
        result = self.place(target.x, target.y)
        if result is False: return 'deferred'
        if result is None:
            # A newer unsupported point retires the old visual pointer. It
            # must not leave the companion pointing at a previous target.
            if self._home is not None:
                restored = self.place(*self._home)
                if restored is False: return 'deferred'
                self._home = None
            self._seen = target
            return 'unsupported'
        self._seen = target
        self._home = home
        return 'placed'
