"""Apply only to a prepared tree: preserve native receipt and original verifier."""
def patch_tree(root,once):
    p=root/'freefall/server/dispatch.py';s=p.read_text()
    s=once(s,'        if cmd.verb == "open":\n            self.opened(result)\n        return result',
           '''        if cmd.verb == "open":
            from computer_engine.runtime.submitted_open import record_gio
            record_gio(self, cmd, frame, result, observed)
            self.opened(result)
        return result''')
    p.write_text(s)
    p=root/'freefall/server/session.py';s=p.read_text()
    s=once(s,'''                    not_front = await self.instant_in_front(opened, self.opened_kind)
                    if not_front and self.mode == "drive":''',
           '''                    gio_submitted = getattr(b.executor, "gio_receipt", None) is not None
                    if gio_submitted:
                        from computer_engine.runtime.submitted_open import verify_instant_gio
                        not_front = await verify_instant_gio(b)
                    else:
                        not_front = await self.instant_in_front(opened, self.opened_kind)
                    if not_front and self.mode == "drive" and not gio_submitted:''')
    p.write_text(s)
    p=root/'freefall/brain/loop.py';s=p.read_text()
    s=once(s,'''        if self.cfg.dry_run or not isinstance(text, str) or not SCHEME.match(text.strip()):
            return None
        if self._last_open_url is None''',
           '''        from computer_engine.runtime.submitted_open import previous_gio
        if not self.cfg.dry_run and (submitted := previous_gio(self.executor, text)) is not None:
            return max(0.0, self.clock.now() - submitted.posted_t)
        if self.cfg.dry_run or not isinstance(text, str) or not SCHEME.match(text.strip()):
            return None
        if self._last_open_url is None''')
    s=once(s,'''            self.feedback.append(
                f"{cmd.as_written} already ran {opened_ago:.0f} s ago, so it was not opened again: each open "
                "makes a new tab. The page is open (in Background mode it may be behind the window in front) and "
                "may still be loading. If opening it was the task, write done; otherwise go on with the next step."
            )''',
           '''            from computer_engine.runtime.submitted_open import previous_gio
            if previous_gio(self.executor, cmd.args.get("text")) is not None:
                self.feedback.append(
                    f"{cmd.as_written} already submitted an application launch. Do not launch it again; "
                    "observe the actual application window on a new screenshot before reporting success."
                )
            else:
                self.feedback.append(
                    f"{cmd.as_written} already ran {opened_ago:.0f} s ago, so it was not opened again: each open "
                    "makes a new tab. The page is open (in Background mode it may be behind the window in front) and "
                    "may still be loading. If opening it was the task, write done; otherwise go on with the next step."
                )''')
    s=once(s,'''        """step_done about the whole task on the settled frame."""
        if self._frames_held_now():''',
           '''        """step_done about the whole task on the settled frame."""
        from computer_engine.runtime.submitted_open import fresh_gio_frame, has_visual_decider
        if getattr(self.executor, "gio_receipt", None) is not None and not has_visual_decider(self):
            return None
        if not await fresh_gio_frame(self):
            return None
        if self._frames_held_now():''')
    s=once(s,'''        # The caller settled: the done turn may have acted, judge the frame that shows it.
        if why := self._app_check():''',
           '''        # The caller settled: the done turn may have acted, judge the frame that shows it.
        from computer_engine.runtime.submitted_open import fresh_gio_frame, has_visual_decider
        if getattr(self.executor, "gio_receipt", None) is not None and not has_visual_decider(self):
            return None
        if not await fresh_gio_frame(self):
            return None
        if why := self._app_check():''')
    p.write_text(s)
