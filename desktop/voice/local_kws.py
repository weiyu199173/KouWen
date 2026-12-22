"""Fixed, local acoustic wake candidates. An acoustic hit is NOT a valid wake."""
from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import threading

from .local_asr import ASRError, ENGINE_VERSION, SAMPLE_RATE, _check_pcm, _check_local_root, _local_file

# Fixed official release asset with the INT8 encoder/joiner and FP32 decoder.
# The unpacked artifact digest and size are checked, not just the filename.
FILES = {
    "encoder": ("encoder-epoch-13-avg-2-chunk-16-left-64.int8.onnx",4599656,
                "408bbd740838c42d5bf6d1c5b80b3c88b616c7860b92d980328b5b068c76ae48"),
    "decoder": ("decoder-epoch-13-avg-2-chunk-16-left-64.onnx",759829,
                "63a22dd60f40fff082ac3e09afa507f6787da36df76ded2fbe145fa233e22c21"),
    "joiner": ("joiner-epoch-13-avg-2-chunk-16-left-64.int8.onnx",86629,
               "190d4067b4cc20b72a42a1916e69d92052000fb7051a427ebb1bc72a69207dc1"),
    "tokens": ("tokens.txt",1928,"2d3f32311f9b692b964da3c90e830258d3e78e013cb0c992dbfb15cd5a1a71b0"),
}
UNITS = {
    "你好虚空":tuple("n ǐ h ǎo x ū k ōng".split()),
    "你好叩问":tuple("n ǐ h ǎo k òu w èn".split()),
    "帮忙叩问":tuple("b āng m áng k òu w èn".split()),
    "叩问帮我":tuple("k òu w èn b āng w ǒ".split()),
}
CONFIG = dict(sample_rate=SAMPLE_RATE,feature_dim=80,provider="cpu",num_threads=1,
              max_active_paths=4,keywords_score=1.0,keywords_threshold=.25,num_trailing_blanks=1)
CHUNK=1600
TAIL=10560
MAX_STEPS=512

class KWSError(RuntimeError):
    """Safe user-facing reason; no raw audio, transcription or paths in errors."""

@dataclass(frozen=True, slots=True)
class AcousticWake:
    """Single first/last-timestamp hit, not an authorization or speech endpoint.

    Each landmark comes from the model's actual token timestamps. In particular,
    end_s is the last token timestamp, *not* an estimated physical word end.
    utterance_s is the duration of input excluding artificial flush padding.
    """
    phrase: str
    start_s: float
    end_s: float
    utterance_s: float

def _keyword_file(vocab_path):
    p=Path(__file__).with_name("kws_phrases.txt")
    if p.is_symlink() or not p.is_file():
        raise KWSError("应用中的固定唤醒词表不可用。")
    with p.open("rb") as f:
        raw=f.read(1025)
    if len(raw)>1024:raise KWSError("应用中的固定唤醒词表不符合规格。")
    expected=[" ".join(tokens)+" @"+phrase for phrase,tokens in UNITS.items()]
    if raw.decode("utf-8").splitlines()!=expected:
        raise KWSError("应用中的固定唤醒词表不符合规格。")
    vocab=set()
    with open(vocab_path,encoding="utf-8") as f:
        for line in f:
            symbol,identifier=line.strip().rsplit(" ",1)
            if not identifier.isdecimal() or symbol in vocab:
                raise KWSError("官方模型词表格式异常。")
            vocab.add(symbol)
    if any(not set(seq)<=vocab for seq in UNITS.values()):
        raise KWSError("官方模型词表不覆盖全部四个固定唤醒词。")
    return str(p)

def _observed(phrase,tokens,timestamps,duration):
    expected=UNITS.get(phrase)
    if expected is None or tuple(tokens)!=expected or len(timestamps)!=len(expected):
        return None
    if not all(type(t) in (int,float) and math.isfinite(t) and 0<=t<=duration for t in timestamps):
        return None
    if any(a>b for a,b in zip(timestamps,timestamps[1:])) or timestamps[0]>=timestamps[-1]:
        return None
    return AcousticWake(phrase,float(timestamps[0]),float(timestamps[-1]),duration)

def _read_native_event(spotter,stream,duration):
    # 2.0.4 get_result consumes native event data: the three high-level
    # getters would each read it again. Read all fields from one snapshot.
    raw=spotter.keyword_spotter.get_result(stream)
    phrase=raw.keyword.strip()
    return (True,_observed(phrase,raw.tokens,raw.timestamps,duration)) if phrase else (False,None)

class LocalKWS:
    """Frozen file identities; no microphone, persistent audio or network."""
    def __init__(self,model_dir):
        self.model_dir=Path(model_dir).expanduser().absolute()
        self._lock=threading.Lock()
        self._spotter=None
        self._numpy=None

    def _load(self):
        if self._spotter is not None:return
        try:
            _check_local_root(self.model_dir)
            if self.model_dir.is_symlink() or not self.model_dir.is_dir():
                raise KWSError("本机唤醒模型目录不可用。")
            files={kind:_local_file(self.model_dir/name,size,sha) for kind,(name,size,sha) in FILES.items()}
            config_path=_keyword_file(files["tokens"])
            import numpy
            import sherpa_onnx
            if sherpa_onnx.__version__!=ENGINE_VERSION:
                raise KWSError("本机唤醒引擎与模型版本不匹配。")
            spotter=sherpa_onnx.KeywordSpotter(**files,keywords_file=config_path,**CONFIG)
            probe=spotter.create_stream()
            if probe is None:raise KWSError("本机唤醒引擎没有加载固定词表。")
            self._numpy=numpy
            self._spotter=spotter
        except KWSError:
            raise
        except ASRError:
            raise KWSError("本机唤醒模型文件校验未通过，未切换到在线服务。") from None
        except Exception:
            raise KWSError("本机唤醒检测未能启动；请检查本机依赖和固定模型文件。") from None

    def validate(self):
        """Check engine readiness without touching the microphone."""
        if not self._lock.acquire(blocking=False):
            raise KWSError("本机唤醒检测正在处理上一段语音。")
        try:self._load()
        finally:self._lock.release()

    def find_pcm16(self,pcm:bytes)->AcousticWake|None:
        """Examine one complete, bounded, VAD-selected PCM window; no state reuse."""
        try:_check_pcm(pcm)
        except ASRError:
            raise KWSError("本机唤醒检测须接收 0.5–12 秒单声道 PCM16LE 16 kHz。") from None
        if not self._lock.acquire(blocking=False):
            raise KWSError("本机唤醒检测正在处理上一段语音。")
        samples=None
        try:
            self._load()
            if pcm.count(b"\0")==len(pcm):return None
            numpy=self._numpy; spotter=self._spotter
            samples=numpy.frombuffer(pcm,dtype="<i2").astype(numpy.float32)
            samples*=1.0/32768.0
            duration=len(samples)/SAMPLE_RATE
            stream=spotter.create_stream()
            event=None
            steps=0
            count=0
            # Always finish the whole window so repetition cannot be treated as
            # the same single initial wake. Nothing from one call is retained.
            def drain():
                nonlocal steps,count,event
                while spotter.is_ready(stream):
                    if steps>=MAX_STEPS:
                        raise KWSError("本机唤醒检测达到处理上限。")
                    spotter.decode_stream(stream);steps+=1
                    found,hit=_read_native_event(spotter,stream,duration)
                    if not found:continue
                    count+=1
                    if count>1:return False
                    event=hit
                    if event is None:return False
                    spotter.reset_stream(stream)
                return True
            for start in range(0,len(samples),CHUNK):
                stream.accept_waveform(SAMPLE_RATE,samples[start:start+CHUNK])
                if not drain():return None
            stream.accept_waveform(SAMPLE_RATE,numpy.zeros(TAIL,dtype=numpy.float32))
            stream.input_finished()
            return event if drain() else None
        except KWSError:
            raise
        except Exception:
            raise KWSError("本机唤醒检测未生成可用候选；没有执行操作。") from None
        finally:
            if samples is not None:samples.fill(0)
            self._lock.release()
