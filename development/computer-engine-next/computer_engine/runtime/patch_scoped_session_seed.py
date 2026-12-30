"""Exact opt-in seed/scoped-gate hooks, applied only to prepared upstream source."""
# Inert unless the authenticated ComputerSession installs its real SessionSeed.
EDITS = [
  [
    "freefall/brain/loop.py",
    "        frames = self.ring.latest(self.cfg.frames_per_turn)\n        frame = frames[-1]\n        # Regenerate zoom labels only if the retry still sees the same frame.",
    "        seed = getattr(self, \"_kouwen_session_seed\", None)\n        prepared = seed if turn == 1 else None\n        if seed is None:\n            frames = self.ring.latest(self.cfg.frames_per_turn)\n        else:\n            selected = seed.enter(self) if prepared is not None else seed.continuation_frame(self)\n            if selected is None:\n                return 0, True  # no fallback planner on stale/unknown/revoked seed\n            frames = [selected]  # exact actual owner observation, not a relabelled newest JPEG\n        frame = frames[-1]\n        # Regenerate zoom labels only if the retry still sees the same frame."
  ],
  [
    "freefall/brain/loop.py",
    "        prefetched = turn == 1 and self._prefetch_first_press(frame, table)",
    "        prefetched = prepared is None and turn == 1 and self._prefetch_first_press(frame, table)"
  ],
  [
    "freefall/brain/loop.py",
    "        if replan and not self.cfg.guide:\n            replan_task = asyncio.create_task(self._replan_watch(request_t))\n        stream = self.provider.stream(messages, images=images, max_tokens=self.cfg.max_tokens)",
    "        if replan and not self.cfg.guide and prepared is None:\n            replan_task = asyncio.create_task(self._replan_watch(request_t))\n        stream = (self.provider.stream(messages, images=images, max_tokens=self.cfg.max_tokens)\n                  if prepared is None else prepared.stream())"
  ],
  [
    "freefall/brain/loop.py",
    "            pt = getattr(self.provider, \"timing\", None)\n            headers_t = _mono_to_session",
    "            pt = getattr(self.provider, \"timing\", None) if prepared is None else None\n            headers_t = _mono_to_session"
  ],
  [
    "freefall/brain/loop.py",
    "                elif not guard.text.strip() and not self._stopping():",
    "                elif prepared is not None and not guard.text.strip():\n                    stopped = True  # owner retired the prepared line\n                elif not guard.text.strip() and not self._stopping():"
  ],
  [
    "freefall/brain/loop.py",
    "                elif getattr(getattr(self.provider, \"timing\", None), \"truncated\", False) and parser.buffer.strip():",
    "                elif prepared is None and getattr(getattr(self.provider, \"timing\", None), \"truncated\", False) and parser.buffer.strip():"
  ],
  [
    "freefall/brain/loop.py",
    "                self._model_failed = not failed\n                detail = error_text",
    "                self._model_failed = not failed and prepared is None\n                detail = error_text"
  ],
  [
    "freefall/brain/loop.py",
    "        finally:\n            if streamed_any and self.say_stream is not None:",
    "        finally:\n            if prepared is not None:\n                prepared.end_first_turn()\n            if streamed_any and self.say_stream is not None:"
  ],
  [
    "freefall/brain/loop.py",
    "        pt = getattr(self.provider, \"timing\", None)\n        ttft = None",
    "        pt = getattr(self.provider, \"timing\", None) if prepared is None else None\n        ttft = None"
  ],
  [
    "freefall/brain/loop.py",
    "        await self.model_called(turn=turn, timing=pt, images=len(images))\n        if skipped:",
    "        if prepared is None:\n            await self.model_called(turn=turn, timing=pt, images=len(images))\n        else:\n            self._log(\"prepared_first_turn\", turn=turn, commands=n_cmds)\n        if skipped:"
  ],
  [
    "freefall/brain/loop.py",
    "    async def _early_done(self) -> float | None:\n        \"\"\"step_done about the whole task on the settled frame.\"\"\"",
    "    async def _early_done(self, *, prepared=None) -> float | None:\n        \"\"\"step_done about the whole task on the settled frame.\"\"\""
  ],
  [
    "freefall/brain/loop.py",
    "        frame = self.ring.newest()\n        if frame is None:\n            return None\n        if self._app_check():\n            return 0.0\n        # The act-or-wait questions ride along",
    "        frame = self.ring.newest() if prepared is None else prepared.verifier_frame()\n        if frame is None:\n            return None\n        if self._app_check():\n            return 0.0\n        # The act-or-wait questions ride along"
  ],
  [
    "freefall/brain/loop.py",
    "        text += await self._app_state(frame)\n        proved, answers = await table_proof.race(\n            lambda: self._decide([dq.step_done()] + settle.wait_questions(), text=text, images=[frame]),",
    "        text += await self._app_state(frame)\n        if prepared is not None and prepared.verifier_frame() is not frame:\n            return None\n        async def read_step():\n            if prepared is not None and prepared.verifier_frame() is not frame:\n                return None\n            effect=getattr(prepared,\"_direct_effect\",None) if prepared is not None else None\n            if effect is not None:\n                return await effect.read(self,frame,text,[dq.step_done()] + settle.wait_questions())\n            return await self._decide([dq.step_done()] + settle.wait_questions(), text=text, images=[frame])\n        proved, answers = await table_proof.race(\n            read_step,"
  ],
  [
    "freefall/brain/loop.py",
    "        if proved:\n            self.print(f\"early done: the element table shows the task's effect (p={table_proof.PROOF_P:.2f})\")\n            return table_proof.PROOF_P",
    "        if proved:\n            if prepared is not None and not prepared.note_verified(frame, table_proof.PROOF_P):\n                return None\n            self.print(f\"early done: the element table shows the task's effect (p={table_proof.PROOF_P:.2f})\")\n            return table_proof.PROOF_P"
  ],
  [
    "freefall/brain/loop.py",
    "        self.print(f\"early step_done p={answers[0].probability:.2f} ({answers[0].latency_ms:.0f} ms)\")\n        return answers[0].probability",
    "        if prepared is not None and not prepared.note_verified(frame, answers[0].probability):\n            return None\n        self.print(f\"early step_done p={answers[0].probability:.2f} ({answers[0].latency_ms:.0f} ms)\")\n        return answers[0].probability"
  ],
  [
    "freefall/brain/loop.py",
    "        utterance = self.transcript[-1] if self.transcript else task\n        await self.ground_target(utterance, self.ring.newest() or first)",
    "        utterance = self.transcript[-1] if self.transcript else task\n        seed = getattr(self, \"_kouwen_session_seed\", None)\n        if seed is None:\n            await self.ground_target(utterance, self.ring.newest() or first)\n        # A claimed first route already grounds the user's completed request.\n        # Do not issue another grounding request before its exact-frame seed."
  ],
  [
    "freefall/brain/loop.py",
    "            turn += 1\n            early = None\n            if (\n                self._turn_mutated",
    "            turn += 1\n            prepared = seed if turn == 1 else None\n            if seed is not None and turn > 1 and seed.continuation_frame(self) is None:\n                result.status, result.error = \"unverified\", \"owner scope or verified observation unavailable\"\n                break\n            early = None\n            if (\n                self._turn_mutated"
  ],
  [
    "freefall/brain/loop.py",
    "            if self.cfg.guide and self._showed and (self._done_summary is not None or not self._inspected):",
    "            if prepared is not None:\n                prepared.end_first_turn()\n            if prepared is not None or seed is not None and seed.pending_effect():\n                checked=seed\n                if stopped or prepared is not None and n!=1 or self._refused_turn or self._stopping():\n                    result.status, result.error = \"unverified\", \"scoped action was refused or unverified\"\n                    if self._stopping():\n                        result.status, result.summary = \"stopped\", self.killswitch.reason or \"interrupted\"\n                    break\n                no_change = await self._settle()\n                f = None if no_change else await checked.get_readback_frame()\n                if f is None and getattr(checked, \"_c2\", False) and self.decider is not None and self.cfg.early_done_threshold is not None and not self._stopping():\n                    from computer_engine.runtime.c2_reobserve import reobserve_c2\n                    f = await reobserve_c2(checked,self)\n                if self._stopping():\n                    result.status, result.summary = \"stopped\", self.killswitch.reason or \"interrupted\"\n                    break\n                if (f is None or self.decider is None or self.cfg.early_done_threshold is None):\n                    result.status, result.error = \"unverified\", \"no authoritative post-input readback\"\n                    break\n                self._early_wait = None\n                p = await self._early_done(prepared=checked)\n                if self._stopping():\n                    result.status, result.summary = \"stopped\", self.killswitch.reason or \"interrupted\"\n                    break\n                if getattr(checked, \"_c2\", False) and checked.pending_effect() and not self._stopping():\n                    from computer_engine.runtime.c2_reobserve import reobserve_c2\n                    if await reobserve_c2(checked,self) is not None:\n                        self._early_wait = None\n                        p = await self._early_done(prepared=checked)\n                    if self._stopping():\n                        result.status, result.summary = \"stopped\", self.killswitch.reason or \"interrupted\"\n                        break\n                if (p is None or not 0.0 <= p <= 1.0 or self._early_wait\n                        or checked._proof is None or checked.continuation_frame(self) is None):\n                    result.status, result.error = \"unverified\", \"independent action readback was inconclusive\"\n                    break\n                if p >= self.cfg.early_done_threshold:\n                    result.status, result.verified_p = \"done\", p\n                    result.summary = \"verified complete after the original scoped action\"\n                    break\n                self._turn_mutated = False  # verifier already ran; no duplicate step_done on next turn\n                if self._after_repeat(changes0, result):\n                    break\n                continue\n            if seed is not None and stopped:\n                result.status, result.error = \"unverified\", \"owner scope or continuation unavailable\"\n                if self._stopping():\n                    result.status, result.summary = \"stopped\", self.killswitch.reason or \"interrupted\"\n                break\n            if self.cfg.guide and self._showed and (self._done_summary is not None or not self._inspected):"
  ],
  [
    "freefall/server/dispatch.py",
    "        if s.local:\n            s.sent_cmd_id = s.cmd_id  # runs here, in the brain: not withdrawn",
    "        seed = getattr(getattr(s, \"planning\", None), \"_kouwen_session_seed\", None)\n        # The original release-all cleanup must still let go after Stop.\n        seed = seed if seed is not None and not self.releasing() else None\n        if s.local:\n            if seed is not None:\n                return ExecResult(cmd,error=\"stale_target\")\n            s.sent_cmd_id = s.cmd_id  # runs here, in the brain: not withdrawn"
  ],
  [
    "freefall/server/dispatch.py",
    "        s.sent_cmd_id = s.cmd_id\n        reply = await s.request(s.cmd_id, \"computer.commands\", 30, cmds=[item])",
    "        # The original SafetyGate/target/mode/Stop already ran. This is an\n        # extra owner-task/actual frame/scope veto, not a permission grant.\n        if seed is not None and not seed.before_post(cmd, frame, item, s):\n            return ExecResult(cmd, error=\"prepared_scope_unavailable: no input posted\")\n        s.sent_cmd_id = s.cmd_id\n        reply = await s.request(s.cmd_id, \"computer.commands\", 30, cmds=[item])\n        if seed is not None:\n            seed.note_ack(item[\"cmd_id\"],reply)"
  ],
  [
    "freefall/safety/gate.py",
    "        v = self.rule_check(cmd, held)\n        if v is not None and v.action == \"deny\":\n            return v\n        if (system := self.system_check",
    "        v = self.rule_check(cmd, held)\n        if v is not None and v.action == \"deny\":\n            return v\n        scoped = getattr(self, \"_kouwen_scope_admit\", None)\n        if scoped is not None:\n            if scoped(cmd,frame) is not True:\n                return Verdict(\"deny\", \"current C scope or target unavailable\")\n            # The trusted live owner has independently read the precise\n            # target; absence of AX alone is not an extra risk inference.\n            # Keep following system, permission, protected-field, text and\n            # unseen-shell checks; an actual unknown target is denied above.\n            blind = \"\"\n            navigation = getattr(self, \"_kouwen_c2_navigation_target\", None)\n            if navigation is not None and not targets and not focus and not under:\n                # Only an independently attested C2 native navigation field\n                # supplies this normalized role; never replace known AX evidence.\n                native_target = navigation(cmd, frame)\n                if native_target is not None:\n                    targets = [native_target]\n        if (system := self.system_check"
  ],
  [
    "freefall/safety/gate.py",
    "            why = self.fast_allow(cmd, held) if allow_fast else None\n            if why is not None:\n                return Verdict(\"allow\", f\"fast path: {why}\", None, 0.0, \"fast path\", fast=True)\n            score, ms, backend = await self.risk(cmd, frame, context, under, targets)\n            floor = self.floor(cmd, under, targets)",
    "            scoped = getattr(self, \"_kouwen_scope_admit\", None)\n            why = self.fast_allow(cmd, held) if allow_fast and scoped is None else None\n            if why is not None:\n                return Verdict(\"allow\", f\"fast path: {why}\", None, 0.0, \"fast path\", fast=True)\n            if scoped is None:\n                score, ms, backend = await self.risk(cmd, frame, context, under, targets)\n            else:\n                if scoped(cmd,frame) is not True:\n                    return Verdict(\"deny\", \"current C scope expired\")\n                score, ms, backend = None, None, \"owner-scope\"\n            floor = self.floor(cmd, under, targets)"
  ],
  [
    "freefall/safety/gate.py",
    "            if score is None:\n                # No usable score (a broken decider, see risk()): ask rather",
    "            if scoped is not None:\n                # Do not invent a risk probability or accepted confirmation.\n                # Preserve deterministic floor verdicts; unresolved old\n                # confirmation-only constraints fail closed in finalize.\n                v = Verdict(\"confirm\",floor,None,None,backend) if floor else Verdict(\"allow\",\"current C scope\",None,None,backend)\n            elif score is None:\n                # No usable score (a broken decider, see risk()): ask rather"
  ],
  [
    "freefall/safety/gate.py",
    "        if v.action == \"confirm\" and not self.confirmations:\n            closes = self.closes(cmd)",
    "        if v.action == \"confirm\" and not self.confirmations and getattr(self, \"_kouwen_scope_admit\", None) is None:\n            closes = self.closes(cmd)"
  ],
  [
    "freefall/safety/gate.py",
    "        if v.action == \"confirm\" and self.live:\n            ok = False",
    "        if v.action == \"confirm\" and getattr(self, \"_kouwen_scope_admit\", None) is not None:\n            # Scope mode cannot fabricate an approval or open additional\n            # action prompts. Keep hard/protected/ordered safety floors.\n            v = Verdict(\"deny\",v.reason+\" (not covered by C scope safety)\",None,None,\"owner-scope\")\n        if v.action == \"confirm\" and self.live:\n            ok = False"
  ],
  [
    "freefall/server/dispatch.py",
    "            self.interrupt(\"command rejected\")\n            if held_back(error, s, frame):",
    "            self.interrupt(\"command rejected\")\n            prepared = getattr(self, \"_kouwen_session_seed\", None)\n            if prepared is not None and prepared._first_active:\n                self.killswitch.trigger(\"No acknowledgement received; action outcome is unknown; not repeated.\"\n                    if error == NO_ACKNOWLEDGEMENT else \"prepared first action refused or unavailable; not repeated\")\n                return\n            if held_back(error, s, frame):"
  ],
  [
    "freefall/brain/loop.py",
    "        if getattr(self.executor, \"gio_receipt\", None) is not None and not has_visual_decider(self):\n            return None\n        if not await fresh_gio_frame(self):\n            return None\n        if self._frames_held_now():",
    "        if getattr(self.executor, \"gio_receipt\", None) is not None and not has_visual_decider(self):\n            return None\n        if prepared is not None and (not has_visual_decider(self) or getattr(self.decider,\"text_only\",False)):\n            return None  # no text-only/local pseudo visual completion\n        if not await fresh_gio_frame(self):\n            return None\n        if self._frames_held_now():"
  ],
  [
    "freefall/server/session.py",
    "                    if routine is None:\n                        result = await b.run(t.title)\n                    else:\n                        result = await routines.replay(b, routine)",
    "                    if routine is None:\n                        seed = getattr(b, \"_kouwen_session_seed\", None)\n                        request = t.title if seed is None else seed.plan_request(self,t)\n                        report_progress = getattr(seed, \"_kouwen_progress\", None)\n                        if report_progress is not None:report_progress()\n                        result = await b.run(request)\n                        if seed is not None:seed._kouwen_plan_outcome = (result.status, result.verified_p)\n                    else:\n                        result = await routines.replay(b, routine)"
  ],
  [
    'freefall/brain/loop.py',
    '        messages = [Message("system", prompt), Message("user", context)]\n',
    '        if seed is not None and prepared is None:\n            prompt += "\\nScoped computer execution: plan at most ONE physical input action on this observation. After that action wait for the next independently checked screen. If you require a detail inspection, do it alone before a new physical action. Do not append done or a second input to one action; the independent verifier judges the actual complete task."\n        messages = [Message("system", prompt), Message("user", context)]\n'
  ],
  [
    'freefall/brain/loop.py',
    '        if replan and not self.cfg.guide and prepared is None:\n',
    '        if replan and not self.cfg.guide and prepared is None and seed is None:\n'
  ],
  [
    'freefall/brain/loop.py',
    '        stream = (self.provider.stream(messages, images=images, max_tokens=self.cfg.max_tokens)\n                  if prepared is None else prepared.stream())',
    '        stream = (self.provider.stream(messages, images=images, max_tokens=self.cfg.max_tokens, full_completion=True)\n                  if seed is not None and prepared is None and getattr(seed, "_direct_effect", None) is not None else\n                  self.provider.stream(messages, images=images, max_tokens=self.cfg.max_tokens)\n                  if prepared is None else prepared.stream())'
  ],
  [
    'freefall/brain/loop.py',
    '        skipped: list[str] = []\n\n        def handle(parsed: list, now: float, ls: float | None) -> None:\n            nonlocal n_cmds, done_queued, rejected, unfinished, deferred',
    '        skipped: list[str] = []\n        scoped_input_queued=False\n        if seed is not None:\n            from computer_engine.runtime.action_ledger import ACTING as scoped_acting\n        else:scoped_acting=frozenset()\n\n        def handle(parsed: list, now: float, ls: float | None) -> None:\n            nonlocal n_cmds, done_queued, rejected, unfinished, deferred, scoped_input_queued'
  ],
  [
    'freefall/brain/loop.py',
    '            for p in parsed:\n                if done_queued:\n',
    '            for p in parsed:\n                if scoped_input_queued:\n                    # Already selected a physical action or detail inspection from this\n                    # observation; drain the original SSE without queuing\n                    # later lines on the same pre-action frame.\n                    continue\n                if done_queued:\n'
  ],
  [
    'freefall/brain/loop.py',
    '                n_cmds += 1\n                self._turn_commands = n_cmds',
    '                if seed is not None and prepared is None and (p.verb in scoped_acting or p.verb=="inspect"):\n                    scoped_input_queued=True\n                n_cmds += 1\n                self._turn_commands = n_cmds'
  ],
  [
    'freefall/brain/loop.py',
    '        proved, answers = await table_proof.race(\n            read_step,\n            (lambda: els.wait_for(frame.seq, frame.width, frame.height)) if els is not None else None,\n            lambda after: table_proof.prove(task, lines, turn, after, frame, **ok),\n            lambda **kw: self._log("table_proof", turn=turn, **kw),\n        )',
    '        if prepared is not None and getattr(prepared, "_direct_effect", None) is not None:\n            # A scoped direct action needs its exact independent before/after\n            # effect proof. A faster original element-table shortcut cannot\n            # cancel the same required visual verdict and create an unknown.\n            proved, answers = False, await read_step()\n        else:\n            proved, answers = await table_proof.race(\n                read_step,\n                (lambda: els.wait_for(frame.seq, frame.width, frame.height)) if els is not None else None,\n                lambda after: table_proof.prove(task, lines, turn, after, frame, **ok),\n                lambda **kw: self._log("table_proof", turn=turn, **kw),\n            )'
  ]
]
# Dormant C3 prototype only. Existing C1/C2 and ordinary Freefall are unchanged.
EDITS += [('freefall/brain/loop.py',
  '                self._turn_mutated = False  # verifier already ran; no duplicate step_done on next turn\n'
  '                if self._after_repeat(changes0, result):',
  '                self._turn_mutated = False  # verifier already ran; no duplicate step_done on next turn\n'
  '                goal_slices = getattr(checked, "_c3_goal", None)\n'
  '                if goal_slices is not None and not goal_slices.after_verified_turn(turn):\n'
  '                    result.status, result.summary = "goal_paused", "goal not complete; current execution slice stopped"\n'
  '                    break\n'
  '                if self._after_repeat(changes0, result):'),
 ('freefall/tasks/__init__.py',
  '    def done(self, task_id: int, *, reason: str = "") -> Task | None:',
  '    def pause_goal(self, task_id: int) -> bool:\n'
  '        """Dormant C3 prototype: keep the original goal queued, not completed."""\n'
  '        with self.db:\n'
  '            result = self.db.execute("UPDATE tasks SET status=\'queued\', updated=? WHERE id=? AND status=\'active\'",\n'
  '                                     (time.time(), task_id))\n'
  '            if result.rowcount != 1:\n'
  '                return False\n'
  '            self._write_history("task_paused", "goal not complete", task_id)\n'
  '        return True\n'
  '\n'
  '    def done(self, task_id: int, *, reason: str = "") -> Task | None:'),
 ('freefall/server/session.py',
  '            if result.status in ("done", "asked"):\n                self.tasks.note(result.summary or result.status, t.id)',
  '            goal_slices = getattr(getattr(b, "_kouwen_session_seed", None), "_c3_goal", None)\n'
  '            if goal_slices is not None:\n'
  '                if result.status == "done" and not goal_slices.completed(result):\n'
  '                    result.status = "goal_paused"\n'
  '                if (goal_slices.state == "paused" or result.status in ("goal_paused", "unverified", "max_turns", "timeout", "error", "stuck")):\n'
  '                    if await goal_slices.pause_native_task(self, t, result.status):\n'
  '                        return\n'
  '            if result.status in ("done", "asked"):\n'
  '                self.tasks.note(result.summary or result.status, t.id)'),
 ('freefall/server/session.py',
  '        except TimeoutError:\n'
  '            message = with_hint("Task exceeded its time limit", slow_local_hint(self.cfg, self.platform))',
  '        except TimeoutError:\n'
  '            goal_slices = getattr(getattr(b, "_kouwen_session_seed", None), "_c3_goal", None)\n'
  '            if goal_slices is not None and await goal_slices.pause_native_task(self, t, "timeout"):\n'
  '                return\n'
  '            message = with_hint("Task exceeded its time limit", slow_local_hint(self.cfg, self.platform))')]

EDITS += [('freefall/server/session.py', "            async with asyncio.timeout(self.cfg.max_seconds) as deadline:\n                self.task_deadline = deadline  # a Drive ask's wait is added to it", '            goal_slices = getattr(getattr(b, "_kouwen_session_seed", None), "_c3_goal", None)\n            # Explicit private selected C3 resource scope. Original task\n            # duration for every unselected legacy/C2 run stays byte-exact.\n            resource_seconds = goal_slices.max_seconds if goal_slices is not None and goal_slices.selection is not None else self.cfg.max_seconds\n            async with asyncio.timeout(resource_seconds) as deadline:\n                self.task_deadline = deadline  # a Drive ask\'s wait is added to it')]

# Whole C3 goal evidence is distinct from an independently verified action.
EDITS += [('freefall/brain/loop.py',
  '                if p >= self.cfg.early_done_threshold:\n'
  '                    result.status, result.verified_p = "done", p\n'
  '                    result.summary = "verified complete after the original scoped action"',
  '                goal_gate = getattr(checked, "_c3_goal", None)\n'
  '                if p >= self.cfg.early_done_threshold and (goal_gate is None or goal_gate.goal_done(p)):\n'
  '                    result.status, result.verified_p = "done", p\n'
  '                    result.summary = "verified complete after the original scoped action"')]

# Selected C3 strict non-input proposals stay off the native dispatcher.
EDITS += [('freefall/brain/loop.py',
  '                elif not guard.text.strip() and not self._stopping():\n'
  '                    # A stream of role or usage events can end normally.',
  '                elif (not guard.text.strip() and seed is not None and seed._c3_noninput is not None\n'
  '                      and seed._c3_noninput.current(seed,original=True)):\n'
  '                    pass  # exact strict C3 non-input proposal; intentionally no native line\n'
  '                elif not guard.text.strip() and not self._stopping():\n'
  '                    # A stream of role or usage events can end normally.'),
 ('freefall/brain/loop.py',
  '        if n_cmds == 0 and not cut and not skipped and not stopped:\n'
  '            self.feedback.append("Your last reply had no valid command lines. Reply with commands only.")',
  '        if (n_cmds == 0 and not cut and not skipped and not stopped\n'
  '                and not (seed is not None and seed._c3_noninput is not None)):\n'
  '            self.feedback.append("Your last reply had no valid command lines. Reply with commands '
  'only.")'),
 ('freefall/brain/loop.py',
  '            if prepared is not None:\n'
  '                prepared.end_first_turn()\n'
  '            if prepared is not None or seed is not None and seed.pending_effect():',
  '            if prepared is not None:\n'
  '                prepared.end_first_turn()\n'
  '            if prepared is None and seed is not None and seed._c3_noninput is not None:\n'
  '                from computer_engine.runtime.c3_noninput import consume_noninput\n'
  '                observed=await consume_noninput(seed,self,turn,n,stopped)\n'
  '                if self._stopping():\n'
  '                    result.status, result.summary = "stopped", "interrupted"\n'
  '                    break\n'
  '                if observed is True:\n'
  '                    result.status,result.summary,result.verified_p="done","independent current goal '
  'observation",None\n'
  '                    break\n'
  '                if observed is None:\n'
  '                    result.status,result.summary="goal_paused","goal not complete; current observation '
  'unavailable"\n'
  '                    break\n'
  '                self._turn_mutated=False\n'
  '                continue\n'
  '            if prepared is not None or seed is not None and seed.pending_effect():')]


# Selected C3 plans from the real settled scene, with no per-action semantic model query.
EDITS += [('freefall/brain/loop.py',
  '            if prepared is not None or seed is not None and seed.pending_effect():\n'
  '                checked=seed',
  '            if (seed is not None and getattr(seed, "_c3_goal", None) is not None\n'
  '                    and seed._c3_goal.selection is not None\n'
  '                    and (prepared is not None or seed.pending_effect())):\n'
  '                if stopped or (prepared is not None and n!=1) or self._stopping():\n'
  '                    result.status,result.summary="goal_paused","goal retained; input not settled"\n'
  '                    if self._stopping():result.status,result.summary="stopped","interrupted"\n'
  '                    break\n'
  '                settled=await seed.observe_selected_c3_action()\n'
  '                if self._stopping():\n'
  '                    result.status,result.summary="stopped","interrupted"\n'
  '                    break\n'
  '                if not settled or not seed._c3_goal.after_verified_turn(turn):\n'
  '                    result.status,result.summary="goal_paused","goal retained; actual state/budget unavailable"\n'
  '                    break\n'
  '                self._turn_mutated=False\n'
  '                continue  # next model decision reads current scene; no action-success model call\n'
  '            if prepared is not None or seed is not None and seed.pending_effect():\n'
  '                checked=seed')]

# Actual C3 native multiline document proof: original generic Return floors only.
EDITS += [('freefall/safety/gate.py',
  '        scoped = getattr(self, "_kouwen_scope_admit", None)\n'
  '        if scoped is not None:\n'
  '            if scoped(cmd,frame) is not True:',
  '        scoped = getattr(self, "_kouwen_scope_admit", None)\n'
  '        native_document_return = False\n'
  '        if scoped is not None:\n'
  '            if scoped(cmd,frame) is not True:'),
 ('freefall/safety/gate.py',
  '                if native_target is not None:\n'
  '                    targets = [native_target]\n'
  '        if (system := self.system_check',
  '                if native_target is not None:\n'
  '                    targets = [native_target]\n'
  '            document = getattr(self, "_kouwen_c3_document_target", None)\n'
  '            if (document is not None and not targets and not focus and not under\n'
  '                    and (cmd.verb == "type" or cmd.verb == "press" and cmd.as_written == "press return")\n'
  '                    and not held and document(cmd,frame) is True):\n'
  '                # Real native positive document-editable proof, not a fake\n'
  '                # app name/navigation element. Never replace known AX facts.\n'
  '                targets = [{"role":"AXTextArea","kouwen_native_document_attested":True}]\n'
  '                native_document_return = cmd.verb == "press"\n'
  '        if (system := self.system_check'),
 ('freefall/safety/gate.py',
  '        if v is not None and v.reason == MULTILINE_REASON and self._inserts_lines(cmd, targets, app, '
  'held):',
  '        if v is not None and v.reason == MULTILINE_REASON and (\n'
  '                native_document_return or self._inserts_lines(cmd, targets, app, held)):'),
 ('freefall/safety/gate.py',
  '                field = next((el for el in els if return_may_send(el, editor)), None)\n'
  '                term = next',
  '                document = getattr(self, "_kouwen_c3_document_target", None)\n'
  '                native_document_return = (document is not None and not under and not focus and not held\n'
  '                    and cmd.verb == "press" and cmd.as_written == "press return"\n'
  '                    and els == [{"role":"AXTextArea","kouwen_native_document_attested":True}]\n'
  '                    and document(cmd,frame) is True)\n'
  '                field = next((el for el in els if not native_document_return and return_may_send(el, '
  'editor)), None)\n'
  '                term = next')]

# Selected C3 typed checked failure is observation-only, not native success.
EDITS += [('freefall/server/dispatch.py',
  '        if not isinstance(reply, dict) or reply.get("ok") is not True:\n'
  '            error = reply.get("error") if isinstance(reply, dict) else None\n'
  '            return ExecResult(cmd, error=error or "refused by the app")',
  '        if not isinstance(reply, dict) or reply.get("ok") is not True:\n'
  '            if callable(getattr(seed,"known_settled_pointer_failure",None)) and seed.known_settled_pointer_failure(cmd,frame,item["cmd_id"]):\n'
  '                from computer_engine.runtime.c3_pointer_failure import SETTLED_POINTER_FAILURE\n'
  '                return ExecResult(cmd,error=SETTLED_POINTER_FAILURE) # remains actual failure, never fake '
  'success\n'
  '            error = reply.get("error") if isinstance(reply, dict) else None\n'
  '            return ExecResult(cmd, error=error or "refused by the app")'),
 ('freefall/server/dispatch.py',
  '        if error or timing.extra.get("verdict") == "deny":\n            self._done_summary = None',
  '        if error:\n'
  '            seed=getattr(self,"_kouwen_session_seed",None)\n'
  '            if callable(getattr(seed,"known_settled_pointer_failure",None)) and seed.known_settled_pointer_failure(cmd,frame,s.cmd_id):\n'
  '                from computer_engine.runtime.c3_pointer_failure import SETTLED_POINTER_FAILURE\n'
  '                if error==SETTLED_POINTER_FAILURE:\n'
  '                    self._done_summary=None\n'
  '                    self.feedback.append("The previous native gesture returned a checked failure with '
  'input released. Observe the actual current scene and choose a different safe next step; do not replay '
  'blindly.")\n'
  '                    return\n'
  '        if error or timing.extra.get("verdict") == "deny":\n'
  '            self._done_summary = None'),
 ('freefall/brain/loop.py',
  '    def _stop_on_refused(self, cmd: Command, why: str) -> None:\n        # A release counts too:',
  '    def _stop_on_refused(self, cmd: Command, why: str) -> None:\n'
  '        seed=getattr(self,"_kouwen_session_seed",None)\n'
  '        if callable(getattr(seed,"known_settled_pointer_failure",None)) and seed.known_settled_pointer_failure(cmd):\n'
  '            return  # exact positive native release; next selected C3 turn must read actual frame first\n'
  '        # A release counts too:')]


# C3 mark consumes logical display turn, never physical input credit.
EDITS += [('freefall/brain/loop.py',
  '                if not settled or not seed._c3_goal.after_verified_turn(turn):\n'
  '                    result.status,result.summary="goal_paused","goal retained; actual state/budget '
  'unavailable"',
  '                from computer_engine.runtime.c3_display_mark import MARK_VERBS\n'
  '                is_display_mark=seed._action is not None and seed._action.verb in MARK_VERBS\n'
  '                advanced=(seed._c3_goal.after_display_mark(turn) if is_display_mark\n'
  '                          else seed._c3_goal.after_verified_turn(turn)) if settled else False\n'
  '                if not advanced:\n'
  '                    result.status,result.summary="goal_paused","goal retained; actual state/budget '
  'unavailable"')]

# Ordinary nonsecure editable field already positively proved by exact original
# native click/field receipt. The original unknown-focus space floor should
# not wrongly reject ordinary text when that positive proof exists. Never
# replace any original AX facts; Return/submission and known protected fields
# keep every original deterministic floor.
EDITS += [('freefall/safety/gate.py',
  '                native_document_return = cmd.verb == "press"\n'
  '        if (system := self.system_check',
  '                native_document_return = cmd.verb == "press"\n'
  '            editable = getattr(self, "_kouwen_c3_editable_target", None)\n'
  '            if (editable is not None and not targets and not focus and not under\n'
  '                    and cmd.verb == "type" and not held and editable(cmd,frame) is True):\n'
  '                targets = [{"role":"AXTextField","kouwen_native_editable_attested":True}]\n'
  '        if (system := self.system_check')]

# Selected C3 current native OS window focus: no synthetic AX role and no
# requirement for an application interface. Only remove the UNKNOWN target
# floor after exact scope/current-frame/actual-window proof. Explicit known
# risk, protected elements, system/permission and text rules still run.
EDITS += [('freefall/safety/gate.py',
  '        native_document_return = False\n        if scoped is not None:',
  '        native_document_return = False\n        window_keyboard = getattr(self, "_kouwen_c3_window_keyboard_target", None)\n'
  '        window_input = bool(window_keyboard is not None and not held and window_keyboard(cmd,frame) is True)\n'
  '        if scoped is not None:'),
 ('freefall/safety/gate.py',
  '                native_document_return or self._inserts_lines(cmd, targets, app, held)):',
  '                native_document_return or (window_input and not targets and not focus and not under and cmd.verb=="press" and list(cmd.args.get("keys") or ())==["return"])\n'
  '                or self._inserts_lines(cmd, targets, app, held)):'),
 ('freefall/safety/gate.py',
  '            unread = self._submits_unseen(cmd, under, targets, held, app, focus)\n        if not unread and self.submits(cmd, held):',
  '            unread = self._submits_unseen(cmd, under, targets, held, app, focus)\n'
  '            if window_input and not targets and not focus and not under and unread=="the focused element is unknown":unread=""\n'
  '        if not unread and self.submits(cmd, held):'),
 ('freefall/safety/gate.py',
  '            if not floor and (presses_focus(cmd) or returns) and not command_element(cmd) and not targets and not under:',
  '            window_keyboard = getattr(self, "_kouwen_c3_window_keyboard_target", None)\n'
  '            window_input = bool(window_keyboard is not None and not held and window_keyboard(cmd,frame) is True)\n'
  '            if not floor and (presses_focus(cmd) or returns) and not command_element(cmd) and not targets and not under and not window_input:')]

# The selected desktop-keyboard lane intentionally has no AX or window focus
# prerequisite. A genuine pending signed frame pair may settle within the
# existing <=50ms pairing window before gate/final post; all original scope,
# physical permission/held state, protected rules and Stop checks still run.
EDITS += [
 ('freefall/safety/gate.py',
  '        v = self.rule_check(cmd, held)\n        if v is not None and v.action == "deny":',
  '        keyboard_metadata = getattr(self, "_kouwen_c3_keyboard_metadata", None)\n'
  '        if callable(keyboard_metadata): await keyboard_metadata(cmd)\n'
  '        v = self.rule_check(cmd, held)\n        if v is not None and v.action == "deny":'),
 ('freefall/server/dispatch.py',
  '        return await super().finalize(cmd, v)\n',
  '        actual = await super().finalize(cmd, v)\n'
  '        note = getattr(self, "_kouwen_c3_keyboard_verdict", None)\n'
  '        if callable(note): note(cmd, actual)\n'
  '        return actual\n'),
 ('freefall/brain/loop.py',
  '    def _finish_timing(self, timing: ActionTiming) -> None:\n        self.timings.append(timing)',
  '    def _finish_timing(self, timing: ActionTiming) -> None:\n'
  '        self.timings.append(timing)\n'
  '        seed = getattr(self,"_kouwen_session_seed",None)\n'
  '        note = getattr(seed,"note_keyboard_dispatch",None)\n'
  '        if callable(note): note(timing)')]


def patch_tree(root,once):
    for name,before,after in EDITS:
        p=root/name
        p.write_text(once(p.read_text(),before,after))
