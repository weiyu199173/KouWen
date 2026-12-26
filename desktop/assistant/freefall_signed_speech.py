"""Original Freefall ASR routed once through the existing signed DSH speech peer.

One exact already-sealed native PCM job, one private loopback admission, and
the original AF_UNIX speech-grant/provider/receipt exchange. No microphone,
new model account, raw-data files, renderer route, or implicit fallback.
"""
from __future__ import annotations
import asyncio,hashlib,hmac,json,secrets,threading,unicodedata
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer

from .freefall_shared_speech import FreefallSharedUtterance,SpeechRetired,SpeechUnconfirmed

_RATE=16000
_FRAME=960


def _yes(fn):
    try:return fn() is True
    except Exception:return False


def transcribe_original_signed_speech(source,job,scope,wav,frames,current,exchange,observe):
    """Consume only the exact real native hard-seal with its original receipt.

    The original Freefall DeepSeekTranscription creates its own WAV and
    multipart request. The per-job local endpoint checks those exact bytes,
    then calls the *same* original signed Node speech exchange once. The Node
    still owns the real official provider/auth and signed raw transcript.
    """
    from freefall.config import Config
    from freefall.audio.stt import DeepSeekTranscription,pcm_to_wav
    from freefall.providers._http import aclose_all
    pcm=job.pcm
    if (not _yes(current) or type(pcm) is not bytes or type(frames) is not int or frames<1 or
            len(pcm)!=frames*_FRAME or type(wav) is not bytes or pcm_to_wav(pcm,_RATE)!=wav):
        raise SpeechRetired('native sealed speech mismatch')
    # A random local bearer is not a DSH/account key.
    bearer=secrets.token_hex(32);retired=threading.Event();lock=threading.Lock()
    attempted=False;receipt=None
    wave_hash=hashlib.sha256(wav).hexdigest()
    def live():return not retired.is_set() and _yes(current)

    class Endpoint(BaseHTTPRequestHandler):
        protocol_version='HTTP/1.0'
        def log_message(self,*args):pass
        def answer(self,code,body):
            raw=json.dumps(body,ensure_ascii=False,separators=(',',':')).encode('utf-8')
            self.close_connection=True
            try:
                self.send_response(code);self.send_header('Content-Type','application/json')
                self.send_header('Content-Length',str(len(raw)));self.send_header('Connection','close')
                self.end_headers();self.wfile.write(raw)
            except OSError:pass

        def do_POST(self):
            nonlocal attempted,receipt
            try:
                self.connection.settimeout(2)
                auth=self.headers.get_all('Authorization') or []
                lengths=self.headers.get_all('Content-Length') or []
                types=self.headers.get_all('Content-Type') or []
                if (self.client_address[0]!='127.0.0.1' or self.path!='/v1/tools/asr' or not live() or
                    len(auth)!=1 or not hmac.compare_digest(auth[0],'Bearer '+bearer) or len(lengths)!=1 or
                    not lengths[0].isascii() or not lengths[0].isdigit() or len(types)!=1 or
                    self.headers.get('Transfer-Encoding') is not None or
                    self.headers.get('Host')!=f'127.0.0.1:{self.server.server_port}'):
                    return self.answer(403,{'error':'speech_denied'})
                length=int(lengths[0])
                if not len(wav)<length<=len(wav)+4096 or '\r' in types[0] or '\n' in types[0] or not types[0].lower().startswith('multipart/form-data;'):
                    return self.answer(403,{'error':'speech_denied'})
                body=self.rfile.read(length)
                if len(body)!=length or not live():return self.answer(403,{'error':'speech_denied'})
                msg=BytesParser(policy=policy.default).parsebytes(b'Content-Type: '+types[0].encode('ascii')+b'\r\n\r\n'+body)
                parts=list(msg.iter_parts())
                if (not msg.is_multipart() or len(parts)!=1 or parts[0].get_content_disposition()!='form-data' or
                    parts[0].get_param('name',header='content-disposition')!='file' or parts[0].get_filename()!='audio.wav' or
                    parts[0].get_content_type()!='audio/wav' or parts[0].get('Content-Transfer-Encoding') is not None or
                    parts[0].get_payload(decode=True)!=wav or not live()):
                    return self.answer(403,{'error':'speech_denied'})
                with lock:
                    if attempted or not live():return self.answer(403,{'error':'speech_denied'})
                    attempted=True
                # The only real signed audio exchange. It already verifies
                # the official peer, grant, WAV identity and signed receipt.
                g,text=exchange(scope,job.ordinal,wav,frames,live,observe=observe)
                if (not live() or type(g) is not dict or g.get('audioHash')!=wave_hash or g.get('epoch')!=scope or
                    g.get('ordinal')!=job.ordinal or g.get('frames')!=frames or type(text) is not str or
                    not text or text!=text.strip() or any(unicodedata.category(c).startswith('C') or c in '\u2028\u2029' for c in text)):
                    raise SpeechUnconfirmed('original signed speech receipt retired')
                with lock:receipt=(g,text)
                self.answer(200,{'text':text})
            except Exception:self.answer(502,{'error':'speech_unconfirmed'})

    server=ThreadingHTTPServer(('127.0.0.1',0),Endpoint)
    server.daemon_threads=True;server.block_on_close=False
    thread=threading.Thread(target=lambda:server.serve_forever(poll_interval=.05),name='kouwen-original-asr-receipt-bridge',daemon=True)
    started=False
    async def run():
        try:
            # Original cloud auto policy: no speculative cloud ASR before
            # the native hard seal. The previous legacy preview does not run
            # in this selected original-provider route.
            config=Config(stt='deepseek:asr')
            stt=DeepSeekTranscription(bearer,f'http://127.0.0.1:{server.server_port}')
            u=FreefallSharedUtterance(config,source,_RATE,current=live,seal_current=current,original_stt=stt)
            u.feed(pcm)
            return await u.seal()
        finally:
            await aclose_all()
    try:
        if not live():raise SpeechRetired('current native speech retired')
        thread.start();started=True
        result=asyncio.run(run())
        with lock:r=receipt
        if (result is None or not live() or r is None or result.source is not source or result.attempts!=1 or
            result.early_used or result.sent_wave_hash!=wave_hash or result.full_wave_hash!=wave_hash or
            result.provider_text!=r[1] or result.provider_text_hash!=hashlib.sha256(r[1].encode()).hexdigest()):
                raise SpeechUnconfirmed('original shared speech has no current signed result')
        # The existing Node receipt signs the original raw provider text.
        # Do not change it to cleaned text or synthesize a new receipt.
        return r
    finally:
        retired.set()
        if started:server.shutdown()
        server.server_close()
        if started:thread.join(1)
