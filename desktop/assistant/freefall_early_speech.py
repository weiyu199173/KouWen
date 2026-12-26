"""Original Freefall EarlyTranscriber on the sole current native VAD stream.

One actor owns the original upstream async provider. Each actual original
waveform is registered by that actor before its numeric loopback request and
may cross the existing signed DSH socket at most once. A true continuation
may cause a different waveform; nothing speculative is a final receipt.
"""
from __future__ import annotations
import asyncio,hashlib,hmac,json,queue,secrets,threading,time,unicodedata
from dataclasses import dataclass,field
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

from .freefall_shared_speech import FreefallSharedUtterance,SpeechRetired,SpeechUnconfirmed

_RATE=16000
_FRAME=960
_MAX=4000

def _yes(fn):
    try:return fn() is True
    except Exception:return False

@dataclass(frozen=True,slots=True,repr=False)
class OriginalEarlyReceipt:
    grant:dict=field(repr=False)
    text:str=field(repr=False)
    sent_frames:int
    sent_hash:str
    final_frames:int
    final_hash:str
    early:bool
    provisional:object|None=field(default=None,repr=False)

class OriginalEarlyActor:
    def __init__(self,source,ordinal,epoch,scope,*,current,exchange,observe,intent_current=None,decide_intent=None,admit_intent=None,decide_questions=None,noise_db=None):
        self.source=source;self.ordinal=ordinal;self.epoch=epoch;self.scope=scope
        self._current=current;self._exchange=exchange;self._observe=observe
        if any(x is not None for x in (intent_current,decide_intent,admit_intent)) and not all(map(callable,(intent_current,decide_intent,admit_intent))):
            raise ValueError('exact original voice intent boundary required')
        self._intent_current=intent_current;self._decide_intent=decide_intent;self._admit_intent=admit_intent
        if decide_questions is not None and (not callable(decide_questions) or type(noise_db) not in (int,float)):
            raise ValueError('native original VAD metadata unavailable')
        self._decide_questions=decide_questions;self._noise_db=noise_db
        self._queue=queue.Queue(maxsize=_MAX+4);self._cancel=threading.Event();self._done=threading.Event()
        self._lock=threading.Lock();self._final_lock=threading.Lock()
        self._final=None;self._final_current=None;self._u=None;self._result=None
        self._expected={};self._attempted=set();self._replies={}
        self._received=hashlib.sha256();self._frames=0
        self._thread=threading.Thread(target=self._run,name='kw-original-early-speech',daemon=True)
        self._thread.start()

    def live(self):return not self._cancel.is_set() and _yes(self._current)

    def feed(self,chunks):
        if not self.live():return False
        if type(chunks) is not tuple or not chunks or any(type(b) is not bytes or len(b)!=_FRAME for b in chunks):
            self.cancel();return False
        try:self._queue.put_nowait(chunks);return True
        except queue.Full:self.cancel();return False

    def cancel(self):
        self._cancel.set()
        u=self._u
        if u is not None:u.request_cancel()

    def finish(self,job,current):
        from .freefall_shared_speech import _yes
        if (job.ordinal!=self.ordinal or job.epoch!=self.epoch or not self.live()
                or not _yes(current) or type(job.pcm) is not bytes or len(job.pcm)%_FRAME):return None
        with self._final_lock:
            if self._final is not None:return None
            self._final=job;self._final_current=current
        try:self._queue.put_nowait(None)
        except queue.Full:self.cancel();return None
        while not self._done.wait(.03):
            if not self.live() or not _yes(current):self.cancel();return None
        return self._result if self.live() and _yes(current) else None

    def _register(self,pcm,rate,early):
        from freefall.audio.stt import pcm_to_wav
        if (not self.live() or rate!=_RATE or type(pcm) is not bytes or not pcm or len(pcm)%_FRAME
                or len(pcm)>len_bytes_max):raise SpeechRetired('invalid original speech waveform')
        wav=pcm_to_wav(pcm,rate);digest=hashlib.sha256(wav).hexdigest();frames=len(pcm)//_FRAME
        with self._lock:
            if digest in self._expected or digest in self._attempted:raise SpeechUnconfirmed('same original waveform is not repeated')
            self._expected[digest]=(wav,frames,early)
        self._observe('waiting_peer')

    def _run(self):
        try:self._result=asyncio.run(self._async())
        except (Exception,asyncio.CancelledError):pass
        finally:
            self._done.set()
            # No audio or raw receipt outside the exact returned result.
            with self._lock:self._expected.clear();self._replies.clear()

    async def _async(self):
        from freefall.config import Config
        from freefall.audio.stt import DeepSeekTranscription,pcm_to_wav
        from freefall.providers._http import aclose_all
        owner=self;bearer=secrets.token_hex(32);transport=threading.Lock()

        class Endpoint(BaseHTTPRequestHandler):
            protocol_version='HTTP/1.0'
            def log_message(self,*args):pass
            def answer(self,code,body):
                raw=json.dumps(body,ensure_ascii=False,separators=(',',':')).encode()
                self.close_connection=True
                try:
                    self.send_response(code);self.send_header('Content-Type','application/json')
                    self.send_header('Content-Length',str(len(raw)));self.send_header('Connection','close')
                    self.end_headers();self.wfile.write(raw)
                except OSError:pass
            def do_POST(self):
                try:
                    self.connection.settimeout(2)
                    auth=self.headers.get_all('Authorization') or [];lengths=self.headers.get_all('Content-Length') or []
                    types=self.headers.get_all('Content-Type') or []
                    if (self.client_address[0]!='127.0.0.1' or self.path!='/v1/tools/asr' or not owner.live()
                        or len(auth)!=1 or not hmac.compare_digest(auth[0],'Bearer '+bearer)
                        or len(lengths)!=1 or not lengths[0].isascii() or not lengths[0].isdigit()
                        or len(types)!=1 or self.headers.get('Transfer-Encoding') is not None
                        or self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}'):
                        return self.answer(403,{'error':'speech_denied'})
                    length=int(lengths[0])
                    if not 44<length<=len_bytes_max+4140 or '\r' in types[0] or '\n' in types[0] or not types[0].lower().startswith('multipart/form-data;'):
                        return self.answer(403,{'error':'speech_denied'})
                    body=self.rfile.read(length)
                    if len(body)!=length or not owner.live():return self.answer(403,{'error':'speech_denied'})
                    msg=BytesParser(policy=policy.default).parsebytes(b'Content-Type: '+types[0].encode('ascii')+b'\r\n\r\n'+body)
                    parts=list(msg.iter_parts())
                    if (not msg.is_multipart() or len(parts)!=1 or parts[0].get_content_disposition()!='form-data'
                        or parts[0].get_param('name',header='content-disposition')!='file'
                        or parts[0].get_filename()!='audio.wav' or parts[0].get_content_type()!='audio/wav'
                        or parts[0].get('Content-Transfer-Encoding') is not None):
                        return self.answer(403,{'error':'speech_denied'})
                    wav=parts[0].get_payload(decode=True);digest=hashlib.sha256(wav).hexdigest()
                    with owner._lock:
                        entry=owner._expected.pop(digest,None)
                        if entry is None or entry[0]!=wav or digest in owner._attempted or not owner.live():
                            return self.answer(403,{'error':'speech_denied'})
                        _,frames,early=entry;owner._attempted.add(digest)
                    # An early run may have been superseded; no simultaneous
                    # use of the original paired socket/channel. Different
                    # continued-speech waveform waits for prior cleanup.
                    with transport:
                        if not owner.live():return self.answer(403,{'error':'speech_denied'})
                        g,text=owner._exchange(owner.scope,owner.ordinal,wav,frames,owner.live,
                                                observe=owner._observe,early=early)
                    if (not owner.live() or type(g) is not dict or g.get('audioHash')!=digest
                        or g.get('epoch')!=owner.scope or g.get('ordinal')!=owner.ordinal or g.get('frames')!=frames
                        or type(text) is not str or not text or text!=text.strip()
                        or any(unicodedata.category(c).startswith('C') or c in '\u2028\u2029' for c in text)):
                        raise SpeechUnconfirmed('original signed speech receipt retired')
                    with owner._lock:owner._replies[digest]=(g,text,frames,early)
                    self.answer(200,{'text':text})
                except Exception:self.answer(502,{'error':'speech_unconfirmed'})
        server=ThreadingHTTPServer(('127.0.0.1',0),Endpoint)
        server.daemon_threads=True;server.block_on_close=False
        thread=threading.Thread(target=lambda:server.serve_forever(poll_interval=.05),name='kw-original-early-loopback',daemon=True)
        started=False;intents=None
        try:
            if not self.live():return None
            thread.start();started=True
            cfg=Config(stt='deepseek:asr',stt_early='on')
            stt=DeepSeekTranscription(bearer,f'http://127.0.0.1:{server.server_port}')
            if self._decide_questions is not None:
                return await self._run_original_pipeline(stt)
            def after_attempt(pcm,rate,digest,raw):
                if intents is not None:intents.after(pcm,rate,digest,raw)
            u=FreefallSharedUtterance(cfg,self.source,_RATE,current=self.live,
                    seal_current=lambda:_yes(self._final_current),original_stt=stt,before_attempt=self._register,
                    after_attempt=after_attempt if self._decide_intent is not None else None)
            if self._decide_intent is not None:
                from .freefall_voice_intent import OriginalVoiceIntent
                def lookup(digest):
                    with self._lock:return self._replies.get(digest)
                intents=OriginalVoiceIntent(u._stt,current=lambda:self.live() and _yes(self._intent_current),
                    lookup=lookup,decide=self._decide_intent,admit=self._admit_intent,stop=self._cancel)
            self._u=u
            while self.live():
                try:item=self._queue.get_nowait()
                except queue.Empty:
                    await asyncio.sleep(.004);continue
                if item is None:break
                for chunk in item:
                    if not self.live():return None
                    self._received.update(chunk);self._frames+=1;u.feed(chunk)
                    if intents is not None:intents.feed(u)
                    # Give the original EarlyTranscriber actual async
                    # scheduling opportunities even with a burst of PCM.
                    await asyncio.sleep(0)
            provisional=await intents.finish() if intents is not None else None
            job=self._final
            if (not self.live() or job is None or not _yes(self._final_current)
                    or self._frames*_FRAME!=len(job.pcm)
                    or self._received.hexdigest()!=hashlib.sha256(job.pcm).hexdigest()):
                return None
            full=pcm_to_wav(job.pcm,_RATE);full_hash=hashlib.sha256(full).hexdigest()
            r=await u.seal()
            if not self.live() or not _yes(self._final_current) or r is None or r.source is not self.source or r.full_wave_hash!=full_hash:return None
            with self._lock:reply=self._replies.get(r.sent_wave_hash)
            if reply is None:return None
            g,text,frames,early=reply
            if (r.provider_text!=text or r.provider_text_hash!=hashlib.sha256(text.encode()).hexdigest()
                    or r.early_used and not early or not 1<=frames<=self._frames
                    or hashlib.sha256(pcm_to_wav(job.pcm[:frames*_FRAME],_RATE)).hexdigest()!=r.sent_wave_hash):
                return None
            # The original take() (not our own silence guess) confirmed that
            # only quiet followed the exact early prefix. Final fallback may
            # be a real distinct continued waveform, never the same attempt.
            if (not early or not r.early_used) and r.sent_wave_hash!=full_hash:return None
            return OriginalEarlyReceipt(g,text,frames,r.sent_wave_hash,self._frames,full_hash,early,provisional)
        finally:
            if intents is not None:await intents.finish()
            self._u=None
            await aclose_all()
            if started:server.shutdown()
            server.server_close()
            if started:thread.join(1)

    async def _run_original_pipeline(self,stt):
        from freefall.audio.stt import pcm_to_wav
        from .freefall_voice_pipeline_runtime import run_native_voice_pipeline
        from .freefall_voice_intent import OriginalIntentProof
        owner=self;provisional=None
        class CurrentSTT:
            async def transcribe(self,pcm,rate):
                job=owner._final
                # The actual native hard seal, not a speculative result,
                # decides whether this waveform may enter the final lane.
                complete=(job is not None and _yes(owner._final_current) and job.pcm==pcm)
                owner._register(pcm,rate,early=not complete)
                return await stt.transcribe(pcm,rate)
        def lookup(digest):
            with self._lock:return self._replies.get(digest)
        def native_end():
            job=self._final
            if (job is None or not self.live() or not _yes(self._final_current)
                or self._frames*_FRAME!=len(job.pcm)
                or self._received.hexdigest()!=hashlib.sha256(job.pcm).hexdigest()):
                return None
            return job.pcm
        async def chunks():
            first=True
            while self.live():
                try:item=self._queue.get_nowait()
                except queue.Empty:
                    await asyncio.sleep(.004);continue
                if item is None:
                    if native_end() is None:raise SpeechRetired('actual hard seal missing')
                    return
                for b in item:self._received.update(b);self._frames+=1
                if first:
                    first=False
                    # Actual original EnergyVAD's complete pre-roll, not an
                    # inferred onset or a second microphone/VAD.
                    yield b''.join(item),_RATE
                else:
                    for b in item:yield b,_RATE
                await asyncio.sleep(0)
            raise SpeechRetired('native microphone source retired')
        async def admit(g,raw,text,digest,proof):
            nonlocal provisional
            if provisional is not None or not self.live() or not _yes(self._intent_current):return
            r=self._admit_intent(OriginalIntentProof(g,raw,text,digest,proof))
            if asyncio.iscoroutine(r):r=await r
            if r is not None and r is not False:provisional=r
        def final(rec,pcm):pass
        pipeline,rec=await run_native_voice_pipeline(chunks(),native_end=native_end,noise_db=self._noise_db,
            current=self.live,stt=CurrentSTT(),signed_lookup=lookup,decide=self._decide_questions,
            admit=admit,final=final,early=True)
        if not self.live() or native_end() is None or rec is None:return None
        digest,(g,text,frames,early)=rec;job=self._final
        full_hash=hashlib.sha256(pcm_to_wav(job.pcm,_RATE)).hexdigest()
        if not early and digest!=full_hash:return None
        return OriginalEarlyReceipt(g,text,frames,digest,self._frames,full_hash,early,provisional)

len_bytes_max=_MAX*_FRAME
