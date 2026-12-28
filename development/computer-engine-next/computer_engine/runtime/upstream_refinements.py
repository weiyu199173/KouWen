"""Exact source-level refinements to the independent staged Freefall Python tree.

Do not apply to the pristine upstream checkout. Only the computer-planning
provider explicitly opts into strict action streaming.
"""
def patch_tree(root,once):
    p=root/'freefall/providers/base.py';s=p.read_text()
    s=once(s,"    truncated: bool = False\n","    truncated: bool = False\n    terminal_event: bool = False\n    cut_reason: str = ''\n");p.write_text(s)
    p=root/'freefall/providers/_http.py';s=p.read_text()
    s=once(s,"    last: Callable[[dict[str, Any]], bool] | None = None,\n","    last: Callable[[dict[str, Any]], bool] | None = None,\n    strict_action_stream: bool = False,\n")
    s=once(s,"            if data is DONE:\n                handed_off = True","            if data is DONE:\n                if timing:\n                    timing.terminal_event = True\n                handed_off = True")
    s=once(s,"                    pending.append(data)\n                continue\n            if isinstance(event, dict):","                    pending.append(data)\n                    continue\n                if strict_action_stream:\n                    if timing and not timing.terminal_event:\n                        timing.truncated = True\n                        timing.cut_reason = 'malformed stream event'\n                    return\n                continue\n            if isinstance(event, dict):")
    s=once(s,"                if last is not None and last(event):\n                    handed_off = True","                if last is not None and last(event):\n                    if timing:\n                        timing.terminal_event = True\n                    handed_off = True")
    p.write_text(s)
    p=root/'freefall/providers/openai_compatible.py';s=p.read_text()
    s=once(s,'    vendor = "openai-compatible"\n','    vendor = "openai-compatible"\n    strict_action_stream = False\n')
    s=once(s,"            model_spec=self.name,\n","            model_spec=self.name,\n            strict_action_stream=self.strict_action_stream,\n")
    s=once(s,"                if text:\n                    self.timing.mark_token()","                if text and not (self.strict_action_stream and self.timing.terminal_event):\n                    self.timing.mark_token()")
    s=once(s,'                if choice.get("finish_reason") == "length":\n                    self.timing.truncated = True','                reason = choice.get("finish_reason")\n                if reason is not None:\n                    self.timing.terminal_event = True\n                if reason == "length":\n                    self.timing.truncated = True\n                elif self.strict_action_stream and reason not in (None, "stop"):\n                    self.timing.truncated = True\n                    self.timing.cut_reason = f"stream ended: {reason}"')
    s=once(s,"        self.timing.mark_done()\n","        if self.strict_action_stream and not self.timing.terminal_event:\n            self.timing.truncated = True\n            self.timing.cut_reason = self.timing.cut_reason or 'stream ended before terminal event'\n        self.timing.mark_done()\n")
    p.write_text(s)
    from .full_completion_patch import patch_tree as patch_full_completion
    patch_full_completion(root,once)
    p=root/'freefall/brain/loop.py';s=p.read_text()
    anchor='def show_task(task: str) -> bool:\n'
    insert=r'''# Explicit Chinese screen annotations and questions, preserving the
# existing multilingual recognizer and not treating compound actions as draw-only.
SHOW_ZH = re.compile(
    r"^(?:(?:请|帮我|给我|麻烦你|叩问)[，,：:\s]*)*"
    r"(?:(?:在|到)(?:我的)?(?:电脑)?(?:当前)?屏幕(?:上|里)[，,\s]*)?"
    r"(?:(?:画|绘制)(?:一个|个|一条|一幅)?(?:圆(?:形|圈)?|五角星|星形|三角形|矩形|正方形|长方形|椭圆(?:形)?|箭头|直线|线|曲线|示意图|图形|图案)"
    r"|(?:指出|标出|标记出|圈出|高亮|划线标出)[^，。！？；;!?]{1,35})"
    r"(?:[。！？!?！]|吧)?$"
)
SHOW_ZH_ACTION = re.compile(
    r"(?:然后|接着|之后|后|并且|并|再)(?:帮我)?(?:打开|关闭|点击|输入|按下|发送|提交|保存|删除|支付|执行)"
)
QUESTION_ZH = re.compile(
    r"^(?:(?:请问|请|叩问)[，,：:\s]*)?"
    r"(?:你?(?:能|可以)(?:不)?看到[^，。！？；;!?]{1,35}(?:吗|么)"
    r"|(?:这个|那个|这里|那里|屏幕上(?:的)?[^，。！？；;!?]{0,20})(?:是什么|在哪里|在哪儿|有何含义)"
    r"|(?:这|那)是什么)"
    r"[。！？!?]?$"
)


'''
    s=once(s,anchor,insert+anchor)
    s=once(s,'    if SHOW_TASK.search(task) or (MARK_TASK.search(task) and not MARK_ACTION.search(task)):','    if SHOW_ZH.fullmatch(task.strip()) and not SHOW_ZH_ACTION.search(task):\n        return True\n    if SHOW_TASK.search(task) or (MARK_TASK.search(task) and not MARK_ACTION.search(task)):')
    s=once(s,'return not (self._spoke and QUESTION_TASK.search(task))','return not (self._spoke and (QUESTION_TASK.search(task) or (QUESTION_ZH.fullmatch(task.strip()) and not SHOW_ZH_ACTION.search(task))))')
    p.write_text(s)

    p=root/'freefall/point/dexter.py';s=p.read_text()
    s=once(s,'if line is None or dropped:', 'if line is None or dropped or should_stop():')
    p.write_text(s)

    p=root/'freefall/server/dispatch.py';s=p.read_text()
    # Preserve the existing machine cause through the normal task error event.
    # This changes only the explanation, never the original retry/Stop decision.
    s=once(s,'                self.killswitch.trigger(timing.extra.get("stop_reason") or "command failed or denied")',
           '                self.killswitch.trigger(timing.extra.get("stop_reason") or ("No acknowledgement received; action outcome is unknown; not repeated." if error == NO_ACKNOWLEDGEMENT else "command failed or denied"))')
    p.write_text(s)
    from .patch_gio_open import patch_tree as patch_gio
    patch_gio(root,once)
