"""Use native ROI only for a strict continued C inspect, after original gate."""
def patch_loop(s,once):
    s=once(s,'''        elif cmd.verb == "inspect":
            self._inspect(cmd, frame)
        elif cmd.verb == "done":''','''        elif cmd.verb == "inspect":
            # A strict native C must not enlarge its old low-resolution JPEG
            # as if it were new detail, and the original gate must run first.
            if getattr(self,"_kouwen_session_seed",None) is None:
                self._inspect(cmd, frame)
        elif cmd.verb == "done":''')
    s=once(s,'''        frame = frames[-1]
        # Regenerate zoom labels only if the retry still sees the same frame.''','''        frame = frames[-1]
        if seed is not None:
            self.extra_images=[];self._retry_zoom=None;self._inspect_source=None
        # Regenerate zoom labels only if the retry still sees the same frame.''')
    return once(s,'''        if self.extra_images:
            # The number of full screenshots is only known on this turn.''','''        if seed is not None and prepared is None:
            from computer_engine.runtime.native_detail import slot_for
            detail=slot_for(seed)
            crop=detail.offer(frame) if detail is not None else None
            if crop is not None:self.extra_images=[crop]
        if self.extra_images:
            # The number of full screenshots is only known on this turn.''')
def patch_dispatch(s,once):
    s=once(s,'''        if cmd.verb == "inspect":
            await s.emit("ink.draw", shape="rect", params=cmd.args, color="#4285ff", ttl_ms=1200)''','''        if cmd.verb == "inspect" and seed is None:
            await s.emit("ink.draw", shape="rect", params=cmd.args, color="#4285ff", ttl_ms=1200)''')
    return once(s,'''        s.sent_cmd_id = s.cmd_id
        reply = await s.request(s.cmd_id, "computer.commands", 30, cmds=[item])
        if seed is not None:
            seed.note_ack(item["cmd_id"],reply)''','''        detail=None
        if seed is not None and cmd.verb=="inspect":
            from computer_engine.runtime.native_detail import slot_for
            detail=slot_for(seed,create=True)
            request=detail.prepare(cmd,frame,item)
            if request is None:return ExecResult(cmd,error="native_detail_unavailable: no input posted")
            item["kouwen_detail"]=request
        s.sent_cmd_id = s.cmd_id
        try:
            reply = await s.request(s.cmd_id, "computer.commands", 1.25 if detail is not None else 30, cmds=[item])
        except BaseException:
            if detail is not None:detail.abort_request()
            raise
        if detail is not None and not detail.accept(item["cmd_id"],reply):
            return ExecResult(cmd,error="native_detail_unavailable: no input posted")
        if seed is not None:
            seed.note_ack(item["cmd_id"],reply)''')
def patch_tree(src,once):
    p=src/"freefall/brain/loop.py";p.write_text(patch_loop(p.read_text(),once))
    p=src/"freefall/server/dispatch.py";p.write_text(patch_dispatch(p.read_text(),once))
