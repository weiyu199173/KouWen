"""Synthetic fixture subprocess for signed local Unix D-only wire.

No actual DSH executable/provider/profile/credential. A leader forks its
own peer in the same owned process group/session, exercising SO_PEERCRED.
"""
import hashlib,hmac,json,os,socket,sys,time
from pathlib import Path

root=Path(sys.argv[1]);secret=sys.argv[2];reviewed=json.loads(sys.argv[3])
descriptor=json.loads(sys.argv[4]);mode=sys.argv[5]
FIELDS=("kind","nonce","expiresAtMs","requestId","op","payloadHash")
encode=lambda v:json.dumps(v,ensure_ascii=False,separators=(",",":")).encode()
sha=lambda v:hashlib.sha256(encode(v)).hexdigest()
mac=lambda v:hmac.new(bytes.fromhex(secret),encode(v),hashlib.sha256).hexdigest()

def record(op,phase,**fields):
    with (root/"synthetic-events.jsonl").open("a",encoding="utf-8") as f:
        f.write(json.dumps(dict(op=op,phase=phase,**fields),ensure_ascii=False)+"\n")

def read_line(s):
    data=bytearray()
    while len(data)<131072:
        b=s.recv(4096)
        if not b:return None
        data.extend(b)
        if b"\n" in data:return json.loads(bytes(data).split(b"\n",1)[0])
    return None

def peer_loop():
    seen=set();index=0
    while True:
        try:
            g=json.loads((root/"grant.json").read_text())
            if (g["nonce"] in seen or g["expiresAtMs"]<time.time()*1000
                    or not hmac.compare_digest(g["mac"],mac(["kouwen-owner-grant-v3",*(g[k] for k in FIELDS)]))):
                time.sleep(.01);continue
            seen.add(g["nonce"])
            op=g["op"];nonce=g["nonce"];req=g["requestId"]
            with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
                s.settimeout(2.0);s.connect(str(root/"bridge.sock"))
                record(op,"connected")
                digest="9"*64 if mode=="wrong_digest" else reviewed
                ready=dict(kind="owner-ready",protocol="kouwen-native-owner-d-only-v1",nonce=nonce,requestId=req,op=op,
                           scopeSha256=digest,proof=mac(["kouwen-d-only-ready-v1",nonce,req,op,g["payloadHash"],digest]))
                if mode=="legacy":
                    ready=dict(kind="owner-ready",protocol="kouwen-native-owner-v3",nonce=nonce,requestId=req,op=op,
                               proof=mac(["kouwen-owner-ready-v3",nonce,req,op,g["payloadHash"]]))
                if mode=="bad_proof":ready["proof"]="0"*64
                s.sendall(encode(ready)+b"\n")
                obj=read_line(s)
                if obj is None:continue
                p=obj["payload"]
                if not hmac.compare_digest(obj["proof"],mac(["kouwen-owner-admit-v3",nonce,req,op,g["payloadHash"]])) or sha(p)!=g["payloadHash"]:continue
                record(op,"payload",taskId=p.get("scope",{}).get("taskId"),
                       revision=p.get("scope",{}).get("revision"),sessionId=p.get("scope",{}).get("sessionId"))
                if (mode,op) in (("hold_observe","d-status"),("hold_d","d")):
                    # Test only: keep the actual synthetic signed socket in
                    # flight until the owning Host lets that operation end.
                    s.recv(1)
                    continue
                if op=="status":
                    data=dict(first=None,dService=True,dReceiver={k:descriptor[k] for k in ("provider","model","reasoningEffort","endpoint","configuration")})
                    kind="status"
                elif op=="describe-d":
                    kind="d-description"
                    data=dict(descriptor=descriptor if all(descriptor.get(k)==v for k,v in p.items()) else None)
                elif op=="d":
                    if mode=="drop_d":continue
                    sc=p["scope"];index+=1
                    assert hashlib.sha256(p["goal"].encode()).hexdigest()==sc["goalHash"]
                    kind="receipt"
                    data=dict(status="submitted",session_ref=sc["sessionId"],proof={
                        **{k:sc[k] for k in ("taskId","revision","requestId","goalHash")},
                        "createdAt":sc["createdAt"] or 12345,"messageId":"fixture-"+req,"insertionSeq":index})
                elif op in ("d-status","d-stop"):
                    kind="d-observation";data=dict(status="unavailable",proof=None,answer=None)
                else:
                    kind="error";data=dict(status="not_admitted")
                packet=dict(nonce=nonce,requestId=req,op=op,seq=1,kind=kind,data=data,
                      proof=mac(["kouwen-owner-reply-v3",nonce,req,op,1,kind,sha(data)]))
                s.sendall(encode(packet)+b"\n")
        except (FileNotFoundError,ConnectionError,TimeoutError,OSError,ValueError,KeyError):
            time.sleep(.01)

# Exact fixture-owned process leader and same session/group descendant.
pid=os.fork()
if pid==0:
    peer_loop()
else:
    os.waitpid(pid,0)
