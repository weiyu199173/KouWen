"""Windows native PCM source using the locked Mini/Freefall sounddevice path.

Mini's Windows client negotiates 24kHz -> native device rate -> 48k/44.1k/16k.
Retain that behavior with one callback stream and Freefall's PCM resampler;
no second audio device, implicit recording, or alternate WS client.
"""
from __future__ import annotations
import asyncio, math, threading
from collections import deque

async def windows_pcm16(*,sample_rate=24000,chunk_ms=40,device=None,_sd=None,_resample=None):
    if sample_rate!=24000 or chunk_ms!=40:raise ValueError('owner PCM requires 24kHz/40ms')
    if _sd is None:
        import sounddevice as _sd
    if _resample is None:
        from freefall.live.base import resample_pcm16 as _resample
    rates=[sample_rate]
    try:
        info=_sd.query_devices(device,kind='input');native=float(info['default_samplerate'])
        if math.isfinite(native) and 0<native<=192000:rates.append(round(native))
    except Exception:pass
    rates=list(dict.fromkeys([*rates,48000,44100,16000]))
    loop=asyncio.get_running_loop();last=None
    for rate in rates:
        # A failed candidate's audio callback cannot enqueue into the next one.
        box={'pending':deque(),'lock':threading.Lock(),'wake':asyncio.Event(),'active':True,'scheduled':False,'gap':False}
        def push(indata,frames,time_info,status,box=box):
            # The default argument binds this exact candidate. A driver may
            # dispatch an old callback after close; never share its state.
            with box['lock']:
                if not box['active']:return
                # No unbounded call_soon_threadsafe backlog; one callback wake.
                if bool(status) or len(box['pending'])>=48:box['gap']=True
                else:box['pending'].append(bytes(indata))
                if not box['scheduled']:
                    box['scheduled']=True
                    try:loop.call_soon_threadsafe(box['wake'].set)
                    except RuntimeError:pass
        stream=None;opened=False
        try:
            stream=_sd.RawInputStream(samplerate=rate,blocksize=round(rate*chunk_ms/1000),device=device,channels=1,dtype='int16',callback=push)
            stream.__enter__();opened=True
            while True:
                await box['wake'].wait()
                with box['lock']:
                    if box['gap']:raise RuntimeError('native microphone lost audio')
                    pcm=box['pending'].popleft() if box['pending'] else None
                    if not box['pending']:box['wake'].clear();box['scheduled']=False
                if pcm is None:continue
                yield _resample(pcm,rate,sample_rate)
        except asyncio.CancelledError:raise
        except Exception as exc:
            last=exc
            # After a stream actually opened, report the fault. Never silently
            # switch sources/replay an incomplete utterance after an input gap.
            if opened:raise
        finally:
            with box['lock']:box['active']=False;box['pending'].clear()
            if stream is not None:
                if opened:stream.__exit__(None,None,None)
                else:
                    try:stream.close()
                    except Exception:pass
    raise RuntimeError('Windows microphone unavailable') from last
