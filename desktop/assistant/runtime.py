"""Opt-in owned llama.cpp child. No downloads, extra arguments, or remote binding."""
from __future__ import annotations
import atexit, hashlib, http.client, json, os, platform, secrets, socket, subprocess, time
from pathlib import Path
from .model import ChatEndpoint

MODEL_SHA="6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
ENGINE_SHA={
    ("Linux","x86_64"):"627340836dfc31fa6f01332f53e03b71cff8ffa47e53e15ab140d13eb55541cd",
    ("Darwin","arm64"):"74726274ab25120e93984f07e32145aea0b871a1e35260d3762d731c2ffa2825",
    ("Darwin","x86_64"):"5efdfd90a23b35053f11789ef9c37c2bf1793fc760318b070256620cdf8a6a58",
    ("Windows","amd64"):"0316ff72ae024abeddbd891b9ac94768f7668feb0abc141e58b8a191ddcff58f",
}

def _verify(path, digest, size=None):
    p=Path(path).expanduser().absolute()
    if p.is_symlink() or not p.is_file() or (size and p.stat().st_size!=size):
        raise ValueError("内置引擎或模型文件缺失，或大小不符。")
    h=hashlib.sha256()
    with p.open("rb") as fp:
        for chunk in iter(lambda:fp.read(2**20),b""):h.update(chunk)
    if h.hexdigest()!=digest:raise ValueError("内置引擎或模型文件校验不通过。")
    return str(p)

class ManagedLocalModel:
    """Call start() once; use the returned endpoint for Assistant(local_model=...)."""
    def __init__(self,engine_path,model_path):
        self.engine=engine_path; self.model=model_path; self.proc=None; self.endpoint=None
    def start(self):
        if self.proc is not None:raise RuntimeError("模型进程已启动。")
        pin=ENGINE_SHA.get((platform.system(),platform.machine().lower()))
        if not pin:raise RuntimeError("没有适用于此系统架构的已登记模型引擎。")
        exe=_verify(self.engine,pin); model=_verify(self.model,MODEL_SHA,1117320736)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port=sock.getsockname()[1]
        key=secrets.token_urlsafe(36)
        # Keep bearer out of argv and the filesystem; do not inherit proxy/provider options.
        env={k:v for k,v in os.environ.items() if k in
             ("SystemRoot","WINDIR","SYSTEMROOT","TEMP","TMP","TMPDIR","HOME","USERPROFILE","LANG")}
        env["LLAMA_API_KEY"]=key
        self.proc=subprocess.Popen([exe,"--model",model,"--alias","xukong-local","--offline",
            "--host","127.0.0.1","--port",str(port),"--threads","2","--threads-batch","2",
            "--parallel","1","--ctx-size","4096","--no-webui"],
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
            cwd=str(Path(exe).parent),env=env,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        atexit.register(self.close)
        try:
            end=time.monotonic()+90
            while self.proc.poll() is None and time.monotonic()<end:
                conn=http.client.HTTPConnection("127.0.0.1",port,timeout=1)
                try:
                    conn.request("GET","/health")
                    r=conn.getresponse(); data=r.read(512)
                    if r.status==200 and json.loads(data).get("status")=="ok":
                        # Verify model fingerprinted launch is gated; no active key in probe.
                        conn.close(); conn=http.client.HTTPConnection("127.0.0.1",port,timeout=1)
                        conn.request("POST","/v1/chat/completions",body=b"{}",headers={"Content-Type":"application/json"})
                        denied=conn.getresponse()
                        if denied.status not in (401,403):raise RuntimeError("模型端点未强制认证。")
                        if self.proc.poll() is not None:raise RuntimeError("模型进程已退出。")
                        self.endpoint=ChatEndpoint(f"http://127.0.0.1:{port}/v1/chat/completions","xukong-local",key,timeout=90)
                        return self.endpoint
                except (OSError, http.client.HTTPException,ValueError):pass
                finally:conn.close()
                time.sleep(.12)
            raise RuntimeError("本地模型启动失败或超时，没有使用外部替代。")
        except BaseException:
            self.close()
            raise
    def close(self):
        p=self.proc
        if p is not None:
            if p.poll() is None:
                p.terminate()
                try:p.wait(4)
                except subprocess.TimeoutExpired:p.kill();p.wait()
            self.proc=None
        self.endpoint=None
        atexit.unregister(self.close)
