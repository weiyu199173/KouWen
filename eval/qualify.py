#!/usr/bin/env python3
"""Small synthetic Chinese app evaluation. No network endpoints or keys configured.
Usage: python qualify.py /path/to/llama-server /path/to/model.gguf EXPECTED_SHA256 output.json
Run only with a trusted build of llama.cpp on permitted hardware. Python 3.11+.
"""
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler
from urllib.error import URLError
import hashlib, json, os, re, resource, secrets, signal, socket, statistics, subprocess, sys, tempfile, time

def normalize(answer):
    return re.sub(r"[。.!！]$", "", answer.strip())

def is_correct(case, answer):
    if type(case["expected"]) is dict:
        try:
            obj=json.loads(answer)
            return obj==case["expected"] and type(obj.get("count")) is int
        except (ValueError,AttributeError):
            return False
    return normalize(answer)==case["expected"]

def run(engine, weights, checksum, output):
    with weights.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=checksum:
            raise ValueError("model digest mismatch")
    with engine.open("rb") as f:
        enginedigest=hashlib.file_digest(f,"sha256").hexdigest()
    cases=json.loads(Path(__file__).with_name("battery.json").read_text(encoding="utf-8"))
    host="127.0.0.1"
    with socket.socket() as probe:
        probe.bind((host,0))
        port=probe.getsockname()[1]
    endpoint=f"http://{host}:{port}"
    client=build_opener(ProxyHandler({}))
    key=secrets.token_hex(32)
    result={"format":1,"engine_sha256":enginedigest,"model_sha256":checksum,"bytes":weights.stat().st_size,
            "ctx":2048,"threads":4,"temperature":0,"max_tokens":32,"samples":[]}
    def save():
        output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="void-qa-") as temp:
        keyfile=Path(temp)/"key"
        keyfile.write_text(key+"\n",encoding="ascii")
        keyfile.chmod(0o600)
        start=time.monotonic()
        proc=subprocess.Popen([str(engine.resolve()),"--model",str(weights.resolve()),"--host",host,"--port",str(port),
                "--alias","void-local","--threads","4","--ctx-size","2048","--parallel","1","--n-gpu-layers","0",
                "--no-webui","--reasoning","off","--api-key-file",str(keyfile)],
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                env={k:os.environ[k] for k in ("PATH","SYSTEMROOT","WINDIR","TEMP","TMP","TMPDIR","LANG","LC_ALL") if k in os.environ})
        try:
            while time.monotonic()-start<140:
                if proc.poll() is not None: raise RuntimeError("engine did not start")
                try:
                    with client.open(endpoint+"/health",timeout=1) as res:
                        if res.status==200: break
                except (OSError,URLError): pass
                time.sleep(.15)
            else:
                raise RuntimeError("engine timed out")
            result["startup_s"]=round(time.monotonic()-start,3)
            print("Ready in",result["startup_s"],flush=True)
            for c in cases:
                msgs=c.get("history",[])+[{"role":"user","content":c["question"]}]
                payload={"model":"void-local","messages":msgs,"temperature":0,"seed":7,"max_tokens":32,"stream":False}
                req=Request(endpoint+"/v1/chat/completions",data=json.dumps(payload).encode(),
                    headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
                t0=time.monotonic()
                with client.open(req,timeout=175) as res: data=json.load(res)
                elapsed=time.monotonic()-t0
                reply=data["choices"][0]["message"]["content"] or ""
                timings=data.get("timings",{})
                sample={"id":c["id"],"reply":reply,"ok":is_correct(c,reply),
                        "elapsed_s":round(elapsed,3),"tokens":data["usage"]["completion_tokens"],
                        "prompt_ms":round(timings["prompt_ms"],2) if "prompt_ms" in timings else None,
                        "generation_ms":round(timings["predicted_ms"],2) if "predicted_ms" in timings else None,
                        "finish":data["choices"][0]["finish_reason"]}
                result["samples"].append(sample)
                print(sample,flush=True)
                save()
        finally:
            if proc.poll() is None:
                proc.terminate()
                try: proc.wait(timeout=8)
                except subprocess.TimeoutExpired: proc.kill(); proc.wait()
        rss=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        result["peak_engine_rss_MiB"]=round(rss/(1024*1024 if sys.platform=="darwin" else 1024),1)
        result["median_elapsed_s"]=round(statistics.median(x["elapsed_s"] for x in result["samples"]),3)
        result["passed"]=sum(x["ok"] for x in result["samples"])
        result["evaluated"]=len(cases)
        gen=[x for x in result["samples"] if x["generation_ms"] and x["tokens"]>1]
        if gen: result["llama_predicted_tokens_per_s"]=round(1000*sum(x["tokens"] for x in gen)/sum(x["generation_ms"] for x in gen),2)
        save()
        print({k:v for k,v in result.items() if k!="samples"})

if __name__=="__main__":
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],Path(sys.argv[4]))
