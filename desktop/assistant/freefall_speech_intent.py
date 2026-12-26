"""Original Freefall partial addressed/intent decision on the actual signed speech prefix.

This does not mint a task, create another model, read a Key or accept a
renderer transcript. The native utterance actor supplies the actual signed
ASR result/current witness, and consumes the original VoicePipeline verdict.
"""
from __future__ import annotations
import asyncio,hashlib,hmac,json,os,re,secrets,stat,time
from dataclasses import dataclass,field
from pathlib import Path
from urllib.parse import urlsplit
from .official_desktop_link import _json,_mac,_kept_dir
from .official_ordinary_link import OfficialOrdinaryLink

_REQ='speech-voice-decision-request.json'
_READY='speech-voice-decision-ready.json'
_RESULT='speech-voice-decision-result.json'
_HEX=re.compile(r'[0-9a-f]{64}\Z')
def _yes(f):
    try:return f() is True
    except Exception:return False

def _hex(s):return type(s) is str and _HEX.fullmatch(s) is not None

def _read(path):
    fd=None
    try:
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        st=os.fstat(fd)
        if not stat.S_ISREG(st.st_mode) or st.st_uid!=os.getuid() or st.st_nlink!=1 or stat.S_IMODE(st.st_mode)!=0o600 or not 0<st.st_size<=4096:return None
        raw=os.read(fd,4097)
        if len(raw)!=st.st_size:return None
        v=json.loads(raw)
        return v if type(v) is dict and _json(v)==raw else None
    except (OSError,ValueError,TypeError):return None
    finally:
        if fd is not None:os.close(fd)

@dataclass(frozen=True,slots=True,repr=False)
class OriginalSpeechIntentDecision:
    decision_nonce:str=field(repr=False)
    raw_text_hash:str=field(repr=False)
    cleaned_text_hash:str=field(repr=False)
    audio_hash:str=field(repr=False)
    epoch:int
    ordinal:int
    probability:float
    # This is evidence, not permission. The original native source must
    # still accept it and choose the original on_intent handoff.

async def decide_signed_original_questions(link,g,raw_text,clean_text,questions,current):
    """Original typed partial/final answers with actual signed source proof."""
    from freefall.decide.base import addressed_to_agent
    from freefall.audio.voice import INTENT_COMPLETE
    partial=questions==[addressed_to_agent(),INTENT_COMPLETE]
    if not partial and questions!=[addressed_to_agent()]:return [],None
    from freefall.audio.utterance import clean_transcript
    from freefall.audio.voice import VoicePipeline
    from freefall.decide.structured import StructuredDecider
    from freefall.providers.deepseek import DeepSeekProvider
    if (type(link) is not OfficialOrdinaryLink or not _yes(current) or not _kept_dir(link.root) or
            type(g) is not dict or type(raw_text) is not str or not raw_text or type(clean_text) is not str or not clean_text or
            clean_transcript(raw_text)!=clean_text):return [],None
    try:
        request=dict(kind='speech-voice-decision-request' if partial else 'speech-voice-decision-final-request',decisionNonce=secrets.token_hex(32),nonce=g['nonce'],requestId=g['requestId'],
                     epoch=g['epoch'],ordinal=g['ordinal'],frames=g['frames'],audioHash=g['audioHash'],
                     goalHash=hashlib.sha256(raw_text.encode()).hexdigest(),cleanedHash=hashlib.sha256(clean_text.encode()).hexdigest())
        if not all(_hex(request[k]) for k in ('nonce','decisionNonce','audioHash','goalHash','cleanedHash')):return [],None
        if type(request['requestId']) is not str or re.fullmatch('[0-9a-f]{24}',request['requestId']) is None:return [],None
        if type(request['epoch']) is not int or request['epoch']<0 or type(request['ordinal']) is not int or request['ordinal']<1 or type(request['frames']) is not int or not 1<=request['frames']<=4000:return [],None
        expires=g['expiresAtMs']
        if type(expires) is not int:return [],None
        request['mac']=_mac(link.secret,['kouwen-speech-voice-decision-request-v1',*request.values()])
    except (KeyError,TypeError,ValueError):return [],None
    ident=None;fd=None;root=link.root;path=root/_REQ
    def live():return _yes(current) and _kept_dir(root) and time.time()*1000<expires
    def check(o,kind,fields,domain,values):
        return (type(o) is dict and set(o)==set(fields) and o.get('kind')==kind and o.get('decisionNonce')==request['decisionNonce'] and
                _hex(o.get('proof')) and hmac.compare_digest(o['proof'],_mac(link.secret,[domain,*values])))
    try:
        if not live():return [],None
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
        st=os.fstat(fd);ident=(st.st_dev,st.st_ino,st.st_mode)
        with os.fdopen(fd,'wb') as f:fd=None;f.write(_json(request))
        ready=None
        # Wait for the actual current official ASR preview receipt and its
        # corresponding private model scope, not a pre-existing visual lease.
        until=time.monotonic()+5.
        while live() and time.monotonic()<until:
            q=_read(root/_READY)
            if type(q) is dict and _hex(q.get('bearer')):
                u=urlsplit(q.get('url',''))
                if (u.scheme=='http' and u.hostname=='127.0.0.1' and u.port and not (u.username or u.password or u.path or u.query or u.fragment)
                    and check(q,'speech-voice-decision-ready',('kind','decisionNonce','url','bearer','proof'),
                              'kouwen-speech-voice-decision-ready-v1',[request['decisionNonce'],q['url'],q['bearer']])):
                    ready=q;break
            await asyncio.sleep(.02)
        if not ready or not live():return [],None
        # Directly use the original Provider and StructuredDecider on the
        # verified loopback scope. No second custom interpretation of words.
        original=StructuredDecider(DeepSeekProvider('deepseek-flash',ready['bearer'],ready['url']))
        answers=await original.decide(questions,text=clean_text)
        probs=[a.probability for a in answers if a.probability is not None]
        if len(probs)!=len(questions) or not live():return [],None
        p=min(probs)
        # Original typed decision reached threshold; require the exact actual
        # model stream to have completed while the same current preview lived.
        until=time.monotonic()+1.
        while live() and time.monotonic()<until:
            q=_read(root/_RESULT)
            if check(q,'speech-voice-decision-result',('kind','decisionNonce','proof'),
                     'kouwen-speech-voice-decision-result-v1',[request['decisionNonce']]):
                return answers,OriginalSpeechIntentDecision(request['decisionNonce'],request['goalHash'],request['cleanedHash'],
                    request['audioHash'],request['epoch'],request['ordinal'],p)
            await asyncio.sleep(.02)
    except Exception:return [],None
    finally:
        # The original actor owns the provider asyncio pool (including STT);
        # do not close another currently running original provider here.
        if fd is not None:os.close(fd)
        if ident is not None:
            try:
                st=path.lstat()
                if (st.st_dev,st.st_ino,st.st_mode)==ident:path.unlink()
            except OSError:pass
    return [],None

async def decide_original_spoken_intent(link,g,raw_text,clean_text,current):
    """Legacy prefix callback: same original threshold and typed decision."""
    from freefall.audio.voice import VoicePipeline,INTENT_COMPLETE
    from freefall.decide.base import addressed_to_agent
    _,proof=await decide_signed_original_questions(link,g,raw_text,clean_text,
        [addressed_to_agent(),INTENT_COMPLETE],current)
    return proof if proof is not None and proof.probability>=VoicePipeline.act_threshold else None

