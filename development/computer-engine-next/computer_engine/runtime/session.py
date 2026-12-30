"""Unified engine's original native owner lane.

The caller uses the existing authenticated native Session, not a second
screen socket, a duplicate executor, or a fabricated permission.
"""
import asyncio,json
from freefall.server.session import Session,cut_off_open
from freefall.audio.utterance import clean_transcript,is_stop
from .targeted import TargetedStopMixin
from .voice import VoiceRuntime

class ComputerSession(TargetedStopMixin,Session):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self._first_ipc=None
        self._first_ipc_sender=None
        self._first_provider_relay=None
        self._direct_owner_runtime=None
        self._direct_selection=None
        self._direct_no_screen=False
        self.voice_input=VoiceRuntime(self,clean_transcript=clean_transcript,is_stop=is_stop,cut_off_open=cut_off_open)
    async def create(self,data):
        from .direct_owner_bootstrap import selection_from_environment,configure_direct_owner,DirectOwnerBootstrap
        from .chained_trial import is_direct_trial
        selection=selection_from_environment()
        if selection is not None:
            if self.owner is not True or self.local or self.ws is None:
                raise ValueError("verified original owner required for direct first")
            configure_direct_owner(self.cfg,selection)
            self._direct_selection=selection
            caps=data.get("capabilities")
            if is_direct_trial(selection.c_trial):
                from .native_frame_factory import CAPABILITY,DISPLAY_WITNESS_CAPABILITY
                from .verified_readback import COMMAND_CLOCK_CAPABILITY
                if (data.get("platform")=="linux" and data.get("mode")=="drive"
                        and data.get("capture")=="screen" and data.get("drive_consent") is True
                        and isinstance(caps,list) and all(c in caps for c in
                            (CAPABILITY,DISPLAY_WITNESS_CAPABILITY,COMMAND_CLOCK_CAPABILITY))):
                    # The sole authenticated C1 owner uses the existing
                    # factory's bounded 16-receipt history. The upstream
                    # default 8-slot JPEG ring otherwise evicts the actual
                    # pre-action frame during a normal independent readback.
                    # Resize only its still-empty original ring under its
                    # own lock; no second active capture, no global config
                    # mutation, and no change to proposal age/permission.
                    from collections import deque
                    from freefall.capture.ring import FrameRing
                    ring=self.ring
                    if type(ring) is not FrameRing:raise ValueError("original trial frame ring required")
                    with ring._lock:
                        if (ring._frames or ring._seq!=0 or ring._waiters or ring._saw_meta
                                or ring.changes or ring.last_changed_t is not None):
                            raise ValueError("trial frame ring must be empty before owner capture")
                        ring._frames=deque(maxlen=16)
            if isinstance(caps,list) and "kouwen.no-screen.v1" in caps:
                # Same authenticated native Client, actual no-device
                # backend. No image or simulated display. The original
                # capture="app" without a target is its no-capture mode.
                if (caps!=["kouwen.no-screen.v1"] or data.get("displays")!=[]
                        or data.get("modes")!=["dry-run"] or data.get("mode")!="dry-run"
                        or data.get("input_backend")!="dry-run" or data.get("target_app") is not None
                        or data.get("drive_consent") is not None or data.get("capture") not in (None,"app")):
                    raise ValueError("actual native no-screen owner scope required")
                self._direct_no_screen=True;data=dict(data,capture="app")
        await super().create(data)
        if selection is not None:
            runtime=DirectOwnerBootstrap(self,selection)
            self._direct_owner_runtime=runtime
            if not runtime.bind():
                runtime.close()
                raise ValueError("actual direct first owner binding unavailable")

    async def emit(self,kind,**data):
        # The actual authenticated original child attests its own verified
        # nonsecret configured recipient, never a parent's requested label.
        if kind=="session.created" and getattr(self,"_direct_selection",None) is not None:
            from .direct_first_provider import describe_direct_first,NAME
            r=describe_direct_first(self.cfg)
            if (r is None or self.owner is not True or self.local or self.ws is None
                    or not data.get("owner_proof") or data.get("provider")!=NAME
                    or data.get("decider")!="local" or data.get("stt")!="off"
                    or "kouwen_direct_receiver" in data):
                raise ValueError("actual direct recipient attestation unavailable")
            data["kouwen_direct_receiver"]={"provider":r.provider,"provider_name":r.provider_name,
                "endpoint":r.endpoint,"configuration":r.configuration,
                "owner_generation":self._direct_selection.generation}
            data["kouwen_direct_no_screen"]=self._direct_no_screen
        return await super().emit(kind,**data)

    def start_warming(self):
        # No legacy memory/audio warm provider traffic before the actual
        # reviewed direct grant. The fixed direct cold hint may warm only
        # on the actual typed Gate's authenticated owner channel; model
        # requests otherwise continue to reuse the original pooled client.
        if self._direct_selection is None:return super().start_warming()

    async def call(self,op,**args):
        if self._direct_selection is not None and op not in ("tasks","task_status","stop"):
            raise ValueError("direct mode requires the reviewed first-decision task lane")
        return await super().call(op,**args)

    def bind_first_provider_relay(self,relay):
        from .keyless_first_provider import BrainFirstProviderRelay
        if (self._direct_selection is not None or self.owner is not True or self._first_provider_relay is not None
                or type(relay) is not BrainFirstProviderRelay or relay.session is not self):
            return False
        self._first_provider_relay=relay
        return True

    def bind_first_ipc(self,lane,*,native_wire=False):
        """Trusted owner bootstrap only; never an IPC/renderer action."""
        from .first_decision_ipc import FirstOwnerIPC,FirstReplyQueue
        if (self.owner is not True or self._first_ipc is not None or
                type(lane) is not FirstOwnerIPC or lane.session is not self):
            return False
        if type(native_wire) is not bool:return False
        if native_wire:
            # The same existing authenticated native WebSocket. One bounded
            # output lane, no new socket/renderer listener; overflow retires
            # just the associated first model attempt.
            if self.ws is None:return False
            queue=FirstReplyQueue(maxsize=128)
            def output(message):
                metrics=getattr(getattr(self,"_direct_owner_runtime",None),"metrics",None)
                try:
                    if queue.put_nowait(message) and metrics is not None:metrics.count("native","firstDeltaCoalesced")
                except asyncio.QueueFull:
                    if metrics is not None:metrics.count("native","firstReplyQueueFull")
                    raise
            if not lane.bind_output(output):return False
            self._first_ipc_sender=asyncio.create_task(self._send_first_ipc(lane,queue))
        self._first_ipc=lane
        # Original authenticated native owner prewarming may already have an
        # actual JPEG/geometry receipt. No frame guess on a clock mismatch;
        # the same first lane may still handle explicitly text-only A/D.
        self.bind_native_frame_factory(lane.generation,lane.clock_ref)
        return True

    def bind_native_frame_factory(self,owner_generation,clock_ref):
        from .native_frame_factory import bind_factory
        return bind_factory(self,owner_generation,clock_ref)
    async def _send_first_ipc(self,lane,queue):
        message=None
        try:
            while self.owner and not self.closing and self._first_ipc is lane:
                message=await queue.get()
                if not self.owner or self.closing or self._first_ipc is not lane:break
                await self.emit("kouwen.first.v1",**message)
                if message.get("op")=="receipt":
                    metrics=getattr(getattr(self,"_direct_owner_runtime",None),"metrics",None)
                    if metrics is not None:metrics.count("native","firstReplySent")
        except asyncio.CancelledError:
            raise
        except Exception:
            metrics=getattr(getattr(self,"_direct_owner_runtime",None),"metrics",None)
            if metrics is not None:metrics.count("native","firstReplySendError")
            if message is not None:lane.output_failed(message)
            lane.retire()
    async def close(self):
        runtime=self._direct_owner_runtime
        if runtime is not None:runtime.close()
        from .native_frame_factory import retire_frame_identity,native_factory
        retire_frame_identity(self)
        geometry=native_factory(self)
        if geometry is not None:geometry.retire()
        from .native_handoff_wire import stop_handoffs
        stop_handoffs(self)
        relay,self._first_provider_relay=self._first_provider_relay,None
        if relay is not None:relay.retire()
        lane,self._first_ipc=self._first_ipc,None
        if lane is None:
            return await super().close()
        lane.retire()  # do not wait on model before original native release
        sender,self._first_ipc_sender=self._first_ipc_sender,None
        if sender is not None:sender.cancel()
        cleanup=asyncio.create_task(lane.close())
        try:return await super().close()
        finally:
            if sender is not None:await asyncio.gather(sender,return_exceptions=True)
            await cleanup
            if runtime is not None and runtime.metrics is not None:runtime.metrics.emit_once()
    async def receive(self,msg):
        if isinstance(msg,bytes):
            if self._direct_no_screen:raise ValueError("no-screen direct owner cannot receive frame or audio bytes")
            if self._direct_selection is not None:
                from freefall.server.session import HEADER
                if len(msg)<HEADER.size or HEADER.unpack_from(msg)[0]!=1:
                    raise ValueError("only original native screen frames in direct owner mode")
            return await super().receive(msg)
        event=json.loads(msg);kind=event['type']
        if kind=="kouwen.connection.hint":
            # The original owner is the only sender; never run legacy
            # startup warm based on frames, renderer or memory sync.
            from .first_decision_ipc import strict_pairs
            runtime=self._direct_owner_runtime
            if runtime is not None and self.owner is True and len(msg.encode("utf-8"))<=1024:
                try:runtime.connection_hint(json.loads(msg,object_pairs_hook=strict_pairs).get("data"))
                except (TypeError,ValueError):pass
            return None
        if self._direct_selection is not None:
            if self._direct_no_screen and kind=="media.frame.meta":
                raise ValueError("no-screen direct owner cannot receive screen metadata")
            if kind in ("input.audio.end","input.text.append","live.start","task.activate","routines.set",
                        "kouwen.speech.start","kouwen.speech.end","kouwen.speech.transcript"):
                raise ValueError("legacy execution/voice input disabled in direct owner mode")
            if kind=="computer.input.nack":
                data=event.get("data",{})
                if type(data) is dict and "kouwen_handoff" not in data and self._direct_owner_runtime is not None:
                    if data.get("scope")=="escape":
                        self._direct_owner_runtime.stop()
                    elif data.get("scope")=="user-input":
                        native_id=self._direct_owner_runtime.retire_executing()
                        if native_id is not None:return await self.stop_task(native_id)
                        from .native_handoff_wire import stop_handoffs
                        stop_handoffs(self)  # only native retained C, not another A/D first turn
                        # Unrelated authorized A/D first requests are not native
                        # input tasks. Do not route a stray user-input nack to
                        # upstream's global Stop.
                        return None
            if kind=="kouwen.speech.cancel" and event.get("data",{}).get("scope")=="task" and self._direct_owner_runtime is not None:
                uid=event["data"].get("id")
                if (type(uid) is not str or not uid.isascii() or not uid.isdecimal()
                        or uid.startswith("0") or len(uid)>19):
                    raise ValueError("exact direct native task id required")
                target=int(uid)
                from .native_handoff_wire import stop_handoffs
                stop_handoffs(self,target)  # retained C may have released its original job already
                native_id=self._direct_owner_runtime.retire_executing(target)
                if native_id is not None:return await self.stop_task(native_id)
                paused=self._direct_owner_runtime.stop_paused_goal(target)
                return None if paused is None else await paused
        from .native_frame_factory import capability,parse_geometry,record_geometry,retire_frame_identity
        if kind=="media.frame.meta" and capability(self):
            try:
                parsed=parse_geometry(self,msg,event)
                result=await super().receive(msg)
                record_geometry(self,parsed)
                return result
            except Exception:
                retire_frame_identity(self)
                raise
        if kind=="client.state" and capability(self):
            result=await super().receive(msg)
            if self.frames_held is not None or self.guard_tripped():retire_frame_identity(self)
            return result
        from .keyless_provider_wire import EVENT as PROVIDER_EVENT,valid_from_host
        if kind==PROVIDER_EVENT:
            from .first_decision_ipc import strict_pairs
            if self.owner is not True or self._first_provider_relay is None or len(msg.encode("utf-8"))>131072:
                raise ValueError("actual paired first provider owner required")
            event=json.loads(msg,object_pairs_hook=strict_pairs)
            if not valid_from_host(event.get("data")):raise ValueError("invalid paired first provider event")
            return self._first_provider_relay.receive(event["data"])
        from .native_handoff_wire import KIND,native_channel,native_required,stop_handoffs
        if kind==KIND:
            lane=native_channel(self)
            if self.owner is not True or not native_required(self) or lane is None:
                raise ValueError("existing strict native handoff required")
            return lane.receive(msg)
        if kind=="kouwen.first.v1":
            from .first_decision_ipc import strict_pairs
            if self.owner is not True or self._first_ipc is None:
                raise ValueError("existing authenticated first provider owner required")
            if len(msg.encode("utf-8"))>131072:
                raise ValueError("oversize first request")
            event=json.loads(msg,object_pairs_hook=strict_pairs)
            if self._first_ipc.dispatch_c3_claim(event['data']):return None
            reply=await self._first_ipc.receive(event['data'])
            if reply is not None and not self._first_ipc.publish_ack(reply):return None
            return reply
        if kind=="computer.command.results" and self.owner is True:
            from .action_ledger import receive_owner_action_results
            receive_owner_action_results(self,msg,event)
            from .answer_overlay import receive_result
            receive_result(self,event,msg)
        if kind=="computer.input.nack" and self.owner is True:
            # The original native owner already stopped its local input.
            # A user-input nack for the sole current prepared C should stop
            # that task, not cancel independent ASR. Escape/full-owner stop
            # and all legacy paths keep their original handling.
            d=event.get("data")
            if isinstance(d,dict) and "kouwen_handoff" in d:
                # Only the actual wire-checked release's own tagged NACK
                # follows its request; never call global stop or cancel ASR.
                from .native_handoff_wire import _pairs,MAX_WIRE,exact,finite_time
                if len(msg.encode("utf-8"))>MAX_WIRE:raise ValueError("oversize handoff nack")
                event=json.loads(msg,object_pairs_hook=_pairs)
                lane=native_channel(self)
                if (not exact(event,("type","id","session","ts","data")) or event["session"]!=self.id
                        or type(event["id"]) is not str or not finite_time(event["ts"])
                        or lane is None or lane.nack(event["data"]) is not True):
                    raise ValueError("unmatched strict native release nack")
                return None
            if isinstance(d,dict) and d.get("scope")=="user-input":
                # A true native Stop during an already frozen handoff must
                # retire that task without waiting for or stopping the mic.
                from .active_c_handoff import handoffs
                hs=handoffs(self)
                if hs and self.current is None:
                    stop_handoffs(self)
                    return None
            seed=getattr(self,"_kouwen_active_c_seed",None)
            job=getattr(self,"_kouwen_active_c_job",None)
            if (isinstance(d,dict) and d.get("scope")=="user-input" and seed is not None
                    and seed._owner is self and seed._native_id==self.current and job is self.job):
                return await self.stop_task(self.current)
        if kind not in ('kouwen.speech.start','kouwen.speech.end','kouwen.speech.transcript','kouwen.speech.cancel'):
            return await super().receive(msg)
        if not self.owner:raise ValueError('owner session required')
        d=event['data']
        if not isinstance(d,dict):raise ValueError('invalid event data')
        uid=d.get('id')
        if uid is None and kind!='kouwen.speech.cancel' or uid is not None and (not isinstance(uid,str) or not uid or len(uid)>128):raise ValueError('invalid event id')
        from computer_engine.speech.pipeline import SpeechStart,SpeechEnd,Transcript,Cancel
        now=self.clock.now()
        if kind=='kouwen.speech.start':return await self.voice_event(SpeechStart(uid,now))
        if kind=='kouwen.speech.end':return await self.voice_event(SpeechEnd(uid,now))
        if kind=='kouwen.speech.transcript':
            rev,text,final=d.get('revision'),d.get('text'),d.get('final')
            if type(rev) is not int or rev<0 or type(final) is not bool or not isinstance(text,str):raise ValueError('invalid transcript')
            return await self.voice_event(Transcript(uid,rev,text,final,now),correction_of=d.get('correction_of'))
        scope=d.get('scope')
        if scope not in ('speech','playback','task'):raise ValueError('invalid stop scope')
        return await self.voice_event(Cancel(uid,scope,'owner_request',now))
    def _install_unified_voice_final(self,offer_final,source_current):
        """Private Host queue binding, no new provider or microphone."""
        if self.owner is not True:raise ValueError("actual owner required")
        self.voice_input.install_unified_final(offer_final,source_current)
    async def _defer_claimed_c(self,result,claim,**trusted_callbacks):
        from .active_c_handoff import defer_claimed_c
        return await defer_claimed_c(self,result,claim,**trusted_callbacks)
    def _complete_c_handoff(self,prior,frame,identity,**trusted_callbacks):
        from .active_c_handoff import complete_c_handoff
        return complete_c_handoff(self,prior,frame,identity,**trusted_callbacks)
    def _install_session_seed(self,brain,native_task_id,seed):
        """Private owner scheduler seam, after Host/native task mapping.

        Not exposed by receive(), call(), MCP or ordinary start(). The same
        original Session.plan runs this Brain; no provider/Brain replacement.
        """
        from .session_seed import SessionSeed
        if type(seed) is not SessionSeed:raise ValueError("trusted C seed required")
        seed.install(brain,self,native_task_id)
    async def _schedule_claimed_c(self,result,claim,**trusted_owner_callbacks):
        """Private same-owner C claim mapping -> original Session.plan only."""
        from .c_scheduler import schedule_claimed_c
        return await schedule_claimed_c(self,result,claim,**trusted_owner_callbacks)
    def brain(self,provider=None,decider=None,planning=False,model=None):
        instance=super().brain(provider,decider,planning=planning,model=model)
        if planning and model is None:
            from freefall.providers.openai_compatible import OpenAICompatibleProvider
            if isinstance(instance.provider,OpenAICompatibleProvider):
                instance.provider.strict_action_stream=True
        return instance
    @staticmethod
    async def serve_owner(host,port,cfg,on_listening=None):
        from freefall.server import serve
        return await serve(host,port,cfg,on_listening=on_listening,session_factory=ComputerSession)
    async def voice_event(self,event,*,correction_of=None):
        """Called by the single local microphone event router for the already active owner session."""
        if not self.owner:
            raise ValueError('owner session required')
        from computer_engine.speech.pipeline import SpeechStart, SpeechEnd, Transcript, Cancel
        if isinstance(event,SpeechStart):
            return self.voice_input.speech_start(event)
        if isinstance(event,SpeechEnd):
            return self.voice_input.speech_end(event)
        if isinstance(event,Transcript):
            return await self.voice_input.transcript(event,correction_of=correction_of)
        if isinstance(event,Cancel):
            return await self.voice_input.cancel(event)
        return None
