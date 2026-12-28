"""Exact optional prepared original WireSink cleanup receipts; never deny cleanup."""
def patch_dispatch(s,once):
    s=once(s,"""        seed = seed if seed is not None and not self.releasing() else None
        if s.local:""","""        cleanup_seed = seed if seed is not None and self.releasing() else None
        seed = seed if seed is not None and not self.releasing() else None
        if s.local:""")
    s=once(s,"""            return ExecResult(cmd, error="prepared_scope_unavailable: no input posted")
        s.sent_cmd_id = s.cmd_id""","""            return ExecResult(cmd, error="prepared_scope_unavailable: no input posted")
        if cleanup_seed is not None:
            cleanup_seed.note_cleanup_before_post(cmd.verb,frame,item,s)
        s.sent_cmd_id = s.cmd_id""")
    s=once(s,"""        if seed is not None:
            seed.note_ack(item["cmd_id"],reply)""","""        if seed is not None:
            seed.note_ack(item["cmd_id"],reply)
        if cleanup_seed is not None:
            cleanup_seed.action_ledger.native_ack(item["cmd_id"],reply)""")
    s=once(s,"""        await s.emit("computer.commands", cmds=[item])
        s.sent_cmd_id = s.cmd_id  # sent: a report from before it is not fresh (plan_app_now)""","""        seed = getattr(self, "_kouwen_session_seed", None)
        if seed is not None:
            seed.note_cleanup_before_post("release",frame,item,s)
        await s.emit("computer.commands", cmds=[item])
        s.sent_cmd_id = s.cmd_id  # sent: a report from before it is not fresh (plan_app_now)""")
    return s
def patch_actions(root,once):
    p=root/"freefall/server/dispatch.py"
    p.write_text(patch_dispatch(p.read_text(),once))
