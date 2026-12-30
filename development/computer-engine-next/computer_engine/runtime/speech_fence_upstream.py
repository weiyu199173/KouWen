"""Exact edits of original prepared Brain/WireSink; no alternate dispatcher."""
def patch_tree(root,once):
    p=root/"freefall/server/dispatch.py";s=p.read_text()
    s=once(s,'''        if seed is not None and not seed.before_post(cmd, frame, item, s):
            return ExecResult(cmd, error="prepared_scope_unavailable: no input posted")''','''        if seed is not None:
            from computer_engine.runtime.c3_speech_fence import before_post as speech_fence
            # Wait only for the existing exact signed pairing grace.
            # Speech fence remains the final check after this await: an
            # onset during pairing must discard the stale physical plan.
            metadata=getattr(seed,"await_keyboard_metadata",None)
            if callable(metadata):await metadata(cmd)
            if await speech_fence(seed,cmd,frame):
                return ExecResult(cmd,error="user_speech_pending: no input posted")
            admitted=seed.before_post(cmd,frame,item,s)
            note=getattr(seed,"note_keyboard_post",None)
            if callable(note):note(cmd,admitted)
            if not admitted:
                return ExecResult(cmd,error="prepared_scope_unavailable: no input posted")''')
    s=once(s,'''        if error or timing.extra.get("verdict") == "deny":
            self._done_summary = None''','''        if error=="user_speech_pending: no input posted":
            from computer_engine.runtime.c3_speech_fence import proves_unposted
            seed=getattr(self,"_kouwen_session_seed",None)
            if seed is not None and proves_unposted(seed,frame,s):
                # Exact local veto, not physical failure/unknown ACK. The
                # enclosing original run reobserves; do not fire killswitch.
                self._done_summary=None
                self._refused_turn=True
                self._refused_line=None
                if self._turn_actions and self._turn_actions[-1]==cmd.as_written:self._turn_actions.pop()
                return
        if error or timing.extra.get("verdict") == "deny":
            self._done_summary = None''')
    p.write_text(s)
    p=root/"freefall/brain/loop.py";s=p.read_text()
    s=once(s,'''        prepared = seed if turn == 1 else None
        if seed is None:
            frames = self.ring.latest''','''        prepared = seed if turn == 1 else None
        if seed is not None:
            from computer_engine.runtime.c3_speech_fence import before_plan
            if not await before_plan(seed):return 0,True
        if seed is None:
            frames = self.ring.latest''')
    s=once(s,'''            if prepared is not None:
                prepared.end_first_turn()
            if prepared is None and seed is not None and seed._c3_noninput is not None:''','''            if prepared is not None:
                prepared.end_first_turn()
            if seed is not None and getattr(seed,"_kouwen_c3_speech_veto",None) is not None:
                from computer_engine.runtime.c3_speech_fence import reobserve_unposted
                # Zero additional physical input: no credit spent, no replay.
                # First proposal without mechanical observation is parked
                # rather than relabelled as successful or retried.
                recovered=prepared is None and await reobserve_unposted(seed,self)
                if self._stopping():
                    result.status,result.summary="stopped","interrupted"
                    break
                if recovered:
                    self._turn_mutated=False
                    turn-=1
                    continue
                seed._kouwen_c3_speech_veto=None
                result.status,result.summary="goal_paused","goal retained; speech interrupted before input"
                break
            if prepared is None and seed is not None and seed._c3_noninput is not None:''')
    p.write_text(s)
