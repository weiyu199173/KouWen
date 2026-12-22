"""Pure local, one utterance in / one *editable* Mandarin transcript out."""
from __future__ import annotations
import hashlib
import os
from pathlib import Path
import stat
import threading
import unicodedata

SAMPLE_RATE = 16000
MIN_AUDIO_BYTES = SAMPLE_RATE       # 0.5 seconds at 2 bytes/sample
MAX_AUDIO_BYTES = 12*SAMPLE_RATE*2 # 12 seconds of actual input
CHUNK_SAMPLES = 1600
TAIL_SAMPLES = SAMPLE_RATE
MAX_DECODER_STEPS = 1024
MAX_TEXT_CHARS = 320
ENGINE_VERSION = "2.0.4"

MODEL_FILES = {
    "model.int8.onnx": (26342340,"68c9c943840f7d9cf3e8a4970ba50f404feb5277f611fa82b7e72267786fa84a"),
    "tokens.txt": (13366,"6fed8c6c248516f38e7faa19404b57413e8ce259f1cbc1fa4aebc86eac32fdfd"),
}

class ASRError(RuntimeError):
    """Only safe messages suitable for the desktop UI; no audio or paths."""

def _local_file(path:Path,size:int,digest:str):
    try:
        if path.is_symlink():
            raise ASRError("语音模型不得通过符号链接加载。")
        info=path.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_size!=size:
            raise ASRError("本地语音模型缺失，或格式不符合此版本。")
        with path.open("rb") as stream:
            # Read exactly the pinned size plus a single byte to detect changes.
            h=hashlib.sha256()
            left=size
            while left>0:
                block=stream.read(min(left,1024*1024))
                if not block:break
                h.update(block);left-=len(block)
            if left or stream.read(1) or h.hexdigest()!=digest:
                raise ASRError("本地语音模型校验失败；没有改用其他服务。")
        return str(path)
    except OSError:
        raise ASRError("无法读取官方本地语音模型文件。") from None

def _check_local_root(path:Path):
    # Packaged assets must be on an app-owned local volume. On Windows reject
    # UNC/device names and mapped network volumes before touching model bytes.
    if os.name=="nt":
        import ctypes
        if len(path.drive)!=2 or path.drive[1]!=":":
            raise ASRError("语音模型须位于本机磁盘；不允许共享网络路径。")
        if ctypes.windll.kernel32.GetDriveTypeW(str(path.anchor)) not in (2,3):
            raise ASRError("语音模型须位于本机磁盘。")
        for part in (path,*path.parents):
            if part.is_symlink() or (hasattr(part,"is_junction") and part.is_junction()):
                raise ASRError("模型路径不得经过链接或目录挂载点。")

def _check_pcm(pcm):
    if type(pcm) is not bytes:
        raise ASRError("语音格式不符；只接收单声道 PCM16LE 字节。")
    n=len(pcm)
    if n<MIN_AUDIO_BYTES or n>MAX_AUDIO_BYTES or n%2:
        raise ASRError("语音须为 0.5 到 12 秒、16 kHz 单声道 PCM16LE。")
    if pcm[:4]==b"RIFF" and pcm[8:12]==b"WAVE":
        raise ASRError("不能直接提交 WAV 容器；只接收 PCM 采样。")

def _visible_transcript(text):
    if not isinstance(text,str) or len(text)>MAX_TEXT_CHARS:
        raise ASRError("语音识别没有返回可用的文字。")
    if any(unicodedata.category(c).startswith("C") for c in text):
        raise ASRError("语音识别文字格式异常。")
    return text.strip()

class LocalASR:
    """Construct from a trusted local model directory chosen by the app, not by a request.

    Does not touch microphone, network, audio files, or authorization. Model file
    paths are not exposed in user errors. Never treat a result as user consent.
    """
    def __init__(self,model_dir):
        self.model_dir=Path(model_dir).expanduser().absolute()
        self._decoder=None
        self._np=None
        self._lock=threading.Lock()

    def _load(self):
        if self._decoder is not None:return
        try:
            _check_local_root(self.model_dir)
            if self.model_dir.is_symlink() or not self.model_dir.is_dir():
                raise ASRError("本地语音模型目录不可用。")
            files={name:_local_file(self.model_dir/name,size,digest) for name,(size,digest) in MODEL_FILES.items()}
            import numpy
            import sherpa_onnx
            if sherpa_onnx.__version__!=ENGINE_VERSION:
                raise ASRError("本地语音识别引擎版本与模型不匹配。")
            decoder=sherpa_onnx.OnlineRecognizer.from_zipformer2_ctc(
                tokens=files["tokens.txt"],model=files["model.int8.onnx"],
                provider="cpu",num_threads=2,sample_rate=SAMPLE_RATE,feature_dim=80,
                enable_endpoint_detection=False,decoding_method="greedy_search")
            self._np=numpy
            self._decoder=decoder
        except ASRError:
            raise
        except Exception:
            raise ASRError("本地语音识别未能启动；请检查该平台的引擎依赖和官方模型文件。") from None

    def validate(self)->None:
        """Optionally initialize and verify readiness, without activating audio capture."""
        if not self._lock.acquire(blocking=False):
            raise ASRError("本地语音识别正在处理上一段。")
        try:self._load()
        finally:self._lock.release()

    def decode_pcm16(self,pcm:bytes)->str:
        _check_pcm(pcm)
        if not self._lock.acquire(blocking=False):
            raise ASRError("本地语音识别正在处理上一段，请稍等。")
        samples=None
        try:
            self._load()
            if pcm.count(b"\0")==len(pcm):
                return ""
            np=self._np
            samples=np.frombuffer(pcm,dtype="<i2").astype(np.float32)
            samples*=1.0/32768.0
            rec=self._decoder
            stream=rec.create_stream()
            steps=0
            def drain():
                nonlocal steps
                while rec.is_ready(stream):
                    if steps>=MAX_DECODER_STEPS:
                        raise ASRError("本地语音识别步骤超限。")
                    rec.decode_stream(stream)
                    steps+=1
            for i in range(0,len(samples),CHUNK_SAMPLES):
                stream.accept_waveform(SAMPLE_RATE,samples[i:i+CHUNK_SAMPLES])
                drain()
            stream.accept_waveform(SAMPLE_RATE,np.zeros(TAIL_SAMPLES,dtype=np.float32))
            stream.input_finished()
            drain()
            return _visible_transcript(rec.get_result_all(stream).text)
        except ASRError:
            raise
        except Exception:
            raise ASRError("本地语音识别未生成可用文字；没有提交或执行指令。") from None
        finally:
            if samples is not None:samples.fill(0)
            self._lock.release()


class PartialStream:
    """One disposable preview. Never pad, finalize or use this text for commands."""

    def __init__(self, owner):
        self._owner = owner
        self._stream = None
        self._bytes = self._steps = 0
        self._failed = False

    def feed(self, pcm: bytes) -> str:
        owner = self._owner
        if not owner._lock.acquire(blocking=False):
            raise ASRError("本机识别忙。")
        samples = None
        try:
            if (self._failed or type(pcm) is not bytes or not pcm or len(pcm) % 2
                    or self._bytes + len(pcm) > MAX_AUDIO_BYTES):
                raise ASRError("预览语音段无效。")
            self._bytes += len(pcm)
            owner._load()
            rec, np = owner._decoder, owner._np
            if self._stream is None:
                self._stream = rec.create_stream()
            samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32)
            samples *= 1.0 / 32768.0
            self._stream.accept_waveform(SAMPLE_RATE, samples)
            while rec.is_ready(self._stream):
                if self._steps >= MAX_DECODER_STEPS:
                    raise ASRError("预览解码超限。")
                rec.decode_stream(self._stream)
                self._steps += 1
            return _visible_transcript(rec.get_result_all(self._stream).text)
        except Exception:
            self._failed = True
            self._stream = None
            raise ASRError("本句实时预览不可用。") from None
        finally:
            if samples is not None:
                samples.fill(0)
            owner._lock.release()
