"""Reproduce a fixed, offline synthetic Mandarin wake-word gate evaluation.

Only report text and hashes; no WAV, PCM, microphone, or external calls.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import file_digest,sha256
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

TTS_ASSETS={
    "model.onnx":"99db0bc8fd0c5033d249fe922db16768b71b4a6b26cfd93d206fbf66c76efb5f",
    "voices.bin":"e64a5a581d8c2a350d848f51c3121657cd83aa07ed6109172177345874a7244c",
    "lexicon-us-en.txt":"7daaab53a181be9885b853a8582bf1838186317e5dadacbcef9c426d6fa0da14",
    "lexicon-zh.txt":"fea060803db3e59193987f1a3436f56917bda09f3b3595b6588e46ae60cebf93",
    "tokens.txt":"931ab2df2400cd65d580a22402024c2347ced8ae9ea300e545144b1aacc48e14",
    "date-zh.fst":"eb8aa079ae3cb81d8f4404992f39d61a0cb990947512b5b8d1e54d1f6980e718",
    "phone-zh.fst":"1ac2b6fa56b1442320c4de7db08353bab8963a2b57f365eebcdd3a2d3562f8d7",
}
KWS_FILES={
    "encoder":("encoder-epoch-13-avg-2-chunk-16-left-64.int8.onnx","408bbd740838c42d5bf6d1c5b80b3c88b616c7860b92d980328b5b068c76ae48"),
    "decoder":("decoder-epoch-13-avg-2-chunk-16-left-64.onnx","63a22dd60f40fff082ac3e09afa507f6787da36df76ded2fbe145fa233e22c21"),
    "joiner":("joiner-epoch-13-avg-2-chunk-16-left-64.int8.onnx","190d4067b4cc20b72a42a1916e69d92052000fb7051a427ebb1bc72a69207dc1"),
    "tokens":("tokens.txt","2d3f32311f9b692b964da3c90e830258d3e78e013cb0c992dbfb15cd5a1a71b0"),
}
PHONES={
    "你好虚空":"n ǐ h ǎo x ū k ōng",
    "你好叩问":"n ǐ h ǎo k òu w èn",
    "帮忙叩问":"b āng m áng k òu w èn",
    "叩问帮我":"k òu w èn b āng w ǒ",
}
RATE=16000
WARMUP=2880
QUIET_TAIL=6400
KWS_CHUNK=1600
KWS_FLUSH=10560
KWS_CONFIG=dict(num_threads=1,sample_rate=RATE,feature_dim=80,max_active_paths=4,keywords_score=1.0,
                keywords_threshold=.25,num_trailing_blanks=1,provider="cpu")
VOICES=(
    ("f-neutral",3,1.0),("f-fast",3,1.14),
    ("m-neutral",58,1.0),("m-slow",58,.86),
)
# Dedicated held evaluation: literal immutable stimuli, no confidence or spelling
# fed back to the detector and no cleanup of the actual ASR transcript.
CASES=(
    ("call-1","positive","你好虚空","你好虚空"),
    ("call-2","positive","你好叩问","你好叩问"),
    ("call-3","positive","帮忙叩问","帮忙叩问"),
    ("call-4","positive","叩问帮我","叩问帮我"),
    ("request-1","positive-command","你好虚空，帮我打开计算器。","你好虚空"),
    ("request-2","positive-command","你好叩问，明天提醒我写笔记。","你好叩问"),
    ("request-3","positive-command","帮忙叩问，查一下日程。","帮忙叩问"),
    ("request-4","positive-command","叩问帮我整理这个列表。","叩问帮我"),
    ("normal-1","ordinary","你好，今天的会议几点开始？",None),
    ("normal-2","ordinary","帮我打开计算器。",None),
    ("normal-3","ordinary","你好，天空为什么这么明亮？",None),
    ("normal-4","ordinary","麻烦你帮忙看看桌面窗口。",None),
    ("near-1","near","你好小黑洞。",None),
    ("near-2","near","你好叩门。",None),
    ("near-3","near","帮忙扣个章。",None),
    ("near-4","near","有空帮我检查一下。",None),
    ("quote-1","context","文档里写着你好虚空，这不是在喊它。",None),
    ("quote-2","context","你好叩问，这四个字是一个口令示例。",None),
    ("negation-1","context","别说帮忙叩问，先等一等。",None),
    ("negation-2","context","叩问帮我，不是说真的，先别动。",None),
    ("mention","context","有人在节目里喊了你好叩问。",None),
    ("repeat","context","你好虚空，重复一下这句话。",None),
    ("homophone-1","diagnostic","你好扣问。",None),
    ("homophone-2","diagnostic","寇问帮我。",None),
)
def digest(path):
    if path.is_symlink() or not path.is_file(): raise ValueError("not a plain pinned local asset: "+path.name)
    with path.open("rb") as f: return file_digest(f,"sha256").hexdigest()

def verify(folder, assets):
    for name,expected in assets.items():
        if digest(folder/name)!=expected: raise ValueError("changed pinned asset: "+name)

def render_engine(tts_dir,sherpa):
    verify(tts_dir,TTS_ASSETS)
    kokoro=sherpa.OfflineTtsKokoroModelConfig(
        model=str(tts_dir/"model.onnx"),voices=str(tts_dir/"voices.bin"),tokens=str(tts_dir/"tokens.txt"),
        lexicon=",".join(str(tts_dir/p) for p in ("lexicon-us-en.txt","lexicon-zh.txt")))
    config=sherpa.OfflineTtsConfig(
        model=sherpa.OfflineTtsModelConfig(kokoro=kokoro,num_threads=2,provider="cpu",debug=False),
        rule_fsts=",".join(str(tts_dir/p) for p in ("phone-zh.fst","date-zh.fst")),max_num_sentences=1)
    if not config.validate(): raise RuntimeError("pinned TTS config invalid")
    return sherpa.OfflineTts(config)

def inputs(tts,np,resample_poly):
    baseline=tuple((f"paired-{i}","paired-baseline",phrase+"。",phrase)
                   for i,phrase in enumerate(PHONES,start=1))
    for id,kind,stim,expected in (*baseline,*CASES):
        voices=(("zf036",22,1.0),("zm009",58,1.0)) if kind=="paired-baseline" else VOICES
        for name,sid,speed in voices:
            u=tts.generate(stim,sid=sid,speed=speed)
            x=np.asarray(u.samples,dtype=np.float32)
            if u.sample_rate!=24000 or x.size==0 or not np.isfinite(x).all():
                raise RuntimeError("bad synthesizer output")
            if kind=="paired-baseline":
                # Original 19:00 render_line + native PCM FFmpeg path: no
                # synthetic extra leading/trailing silence or product VAD.
                active=np.flatnonzero(np.abs(x)>max(.0034,np.max(np.abs(x))*.012))
                if active.size:
                    x=x[max(0,int(active[0])-int(24000*.036)):
                        min(x.size,int(active[-1])+int(24000*.100))].copy()
                if x.size>1000:
                    fade=np.linspace(0.0,1.0,int(24000*.012),dtype=np.float32)
                    x[:fade.size]*=fade
                    x[-fade.size:]*=fade[::-1]
                rms=float(np.sqrt(np.mean(x**2)))
                peak=float(np.max(np.abs(x)))
                if peak<.003: raise RuntimeError("silent baseline synthesis")
                x*=min(.84/peak,.110/max(1e-8,rms))
                source=np.round(np.clip(x,-1,1)*32767).astype("<i2").tobytes()
                pcm=subprocess.run(["ffmpeg","-v","error","-nostdin","-f","s16le","-ac","1","-ar","24000",
                                    "-i","pipe:0","-ac","1","-ar","16000","-f","s16le","pipe:1"],
                                   input=source,capture_output=True,check=True,timeout=10).stdout
                if not pcm or len(pcm)%2: raise RuntimeError("bad PCM resampler output")
                yield {"id":id+"/"+name,"kind":kind,"stimulus":stim,"expected":expected,
                       "voice":sid,"speed":speed},pcm
                continue
            reached=np.flatnonzero(np.abs(x)>.003)
            if reached.size==0: raise RuntimeError("silent synthesis")
            x=x[max(0,int(reached[0])-480):min(x.size,int(reached[-1])+960)]
            x=resample_poly(x,2,3).astype(np.float32)
            peak=float(np.max(np.abs(x)))
            x=x*min(1.0,.78/peak)
            x=np.pad(x,(WARMUP,QUIET_TAIL))
            pcm=np.clip(np.rint(x*32767),-32768,32767).astype("<i2").tobytes()
            yield {"id":id+"/"+name,"kind":kind,"stimulus":stim,"expected":expected,
                   "voice":sid,"speed":speed},pcm
    for id,x in (("silence",np.zeros(40000,np.float32)),
                ("noise",np.random.default_rng(1700).normal(0,.003,40000).astype(np.float32))):
        yield {"id":id,"kind":"non-speech","stimulus":"","expected":None,"voice":None,"speed":None},np.rint(x*32767).astype("<i2").tobytes()

def raw_engine(kws_dir,sherpa,keyword_file):
    verify(kws_dir,{name:h for name,h in KWS_FILES.values()})
    vocab={line.split()[0] for line in (kws_dir/"tokens.txt").read_text(encoding="utf8").splitlines() if line.strip()}
    if any(set(row.split())-vocab for row in PHONES.values()):
        raise ValueError("a keyword is outside the official acoustic inventory")
    with keyword_file.open("x",encoding="utf8") as stream:
        stream.write("".join(f"{p} @{k}\n" for k,p in PHONES.items()))
    return sherpa.KeywordSpotter(**{k:str(kws_dir/name) for k,(name,_) in KWS_FILES.items()},
                                keywords_file=str(keyword_file),**KWS_CONFIG)

def raw_hits(kws,pcm,np):
    audio=np.frombuffer(pcm,dtype="<i2").astype(np.float32)/32768
    stream=kws.create_stream()
    hits=[]
    steps=0
    def drain(fed):
        nonlocal steps
        while kws.is_ready(stream):
            steps+=1
            if steps>1024: raise RuntimeError("decode step limit")
            kws.decode_stream(stream)
            event=kws.keyword_spotter.get_result(stream)
            found=event.keyword.strip()
            if found:
                if found not in PHONES: raise ValueError("unexpected keyword label")
                hits.append({"phrase":found,"delivered_ms":int(fed*1000/RATE),"padding_only":fed>audio.size,
                             "token_s":[round(x,6) for x in event.timestamps]})
                kws.reset_stream(stream)
    for i in range(0,audio.size,KWS_CHUNK):
        a=audio[i:i+KWS_CHUNK]
        stream.accept_waveform(RATE,a)
        drain(i+a.size)
    stream.accept_waveform(RATE,np.zeros(KWS_FLUSH,np.float32))
    stream.input_finished()
    drain(audio.size+KWS_FLUSH)
    return hits

def metrics(rows, key):
    tab={}
    for row in rows:
        expected=row["expected"]; category=row["kind"]
        counts=tab.setdefault(category,Counter())
        seen=row[key]
        values={v["phrase"] for v in seen} if isinstance(seen,list) else ({seen} if seen else set())
        counts["n"]+=1
        counts["any_candidate"]+=bool(values)
        if expected:
            counts["exact_match"]+=values=={expected} and (not isinstance(seen,list) or len(seen)==1)
            counts["wrong_label"]+=bool(values-{expected})
            counts["miss"]+=not values
        else:
            counts["quiet"]+=not values
    return {k:dict(v) for k,v in tab.items()}

def evaluate(tts_dir,kws_dir,asr_dir=None):
    import numpy as np
    import scipy
    from scipy.signal import resample_poly
    import sherpa_onnx as sh
    if (np.__version__, scipy.__version__, sh.__version__) != ("2.3.5","1.17.0","2.0.4"):
        raise RuntimeError("evaluation dependencies differ from frozen versions")
    clips=list(inputs(render_engine(tts_dir,sh),np,resample_poly))
    with TemporaryDirectory(prefix="xukong-held-kws-") as tmp:
        raw=raw_engine(kws_dir,sh,Path(tmp)/"keywords.txt")
        rows=[]
        for note,pcm in clips:
            hits=raw_hits(raw,pcm,np)
            again=raw_hits(raw,pcm,np)
            if hits!=again: raise RuntimeError("fresh stream gave a different result")
            rows.append({**note,"audio_ms":len(pcm)//32,"pcm_sha256":sha256(pcm).hexdigest(),"raw":hits})
    report={"scope":"closed offline synthetic fixture; no live microphone or authorization",
            "dependencies":{"sherpa_onnx":sh.__version__,"numpy":np.__version__,"scipy":scipy.__version__},
            "tts_assets":TTS_ASSETS,"kws_assets":KWS_FILES,"kws_config":KWS_CONFIG,"phones":PHONES,
            "chunk_samples":KWS_CHUNK,"padding":{"leading":WARMUP,"trailing":QUIET_TAIL,"decoder_flush":KWS_FLUSH},
            "raw_counts":metrics(rows,"raw"),"rows":rows,
            "raw_is_independent":True,"paired_baseline_resampling":"render_line preprocessing plus FFmpeg s16le stdin; no added silence",
            "ffmpeg":subprocess.check_output(["ffmpeg","-version"],text=True,timeout=10).splitlines()[0]}
    if asr_dir is not None:
        integrated(report,clips,kws_dir,asr_dir)
    return report

def integrated(report,clips,kws_dir,asr_dir):
    # Implemented using the product adapters, separate from the raw spotter.
    from .local_asr import LocalASR
    from .local_kws import LocalKWS
    from .kws_policy import decide_wake
    from .wake import match_wake
    kws=LocalKWS(kws_dir)
    kws.validate()
    asr=LocalASR(asr_dir)
    asr.validate()
    for row,(_,pcm) in zip(report["rows"],clips):
        acoustic=kws.find_pcm16(pcm)
        transcript=asr.decode_pcm16(pcm)
        gated=decide_wake(transcript,acoustic,require_acoustic=True)
        text_only=match_wake(transcript)
        row["adapter"]=acoustic.phrase if acoustic else None
        row["adapter_span_s"]=[round(acoustic.start_s,6),round(acoustic.end_s,6)] if acoustic else None
        row["asr_transcript"]=transcript
        row["asr_exact"]=text_only.phrase if text_only else None
        row["accepted"]=gated.phrase if gated else None
        row["decision_source"]=gated.source if gated else None
        row["command_draft_generated"]=bool(gated and gated.command)
    report["adapter_counts"]=metrics(report["rows"],"adapter")
    report["accepted_counts"]=metrics(report["rows"],"accepted")
    report["asr_exact_counts"]=metrics(report["rows"],"asr_exact")
    folder=Path(__file__).parent
    report["adapter_source_sha256"]={name:digest(folder/name) for name in ("local_kws.py","kws_policy.py","local_asr.py","wake.py")}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tts-dir",required=True,type=Path)
    p.add_argument("--kws-dir",required=True,type=Path)
    p.add_argument("--asr-dir",type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    if a.out.exists(): p.error("report output already exists")
    r=evaluate(a.tts_dir,a.kws_dir,a.asr_dir)
    with a.out.open("x",encoding="utf8") as f: json.dump(r,f,ensure_ascii=False,indent=2);f.write("\n")
    print(json.dumps({k:v for k,v in r.items() if k.endswith("_counts")},ensure_ascii=False))

if __name__=="__main__": main()

