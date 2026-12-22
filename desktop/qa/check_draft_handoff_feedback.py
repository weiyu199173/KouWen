"""Produce actual loopback Host draft handoff facts using fictional text only."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener
import json

from desktop.assistant import Assistant
from desktop.host import Host, make_server


class VoiceFixture:
    def __init__(self):
        self.busy=False
        self.owner=object()

    def view(self):
        return {"available":True,"active":True,"stage":"wake","hint":"","captureRevision":3}

    def try_draft_view(self):
        return None if self.busy else (self.view(),self.owner,False,None)


def main():
    with TemporaryDirectory() as tmp:
        host=Host(Assistant(Path(tmp)/"profile.sqlite3"))
        host.voice=VoiceFixture()
        with make_server(host) as server:
            thread=Thread(target=server.serve_forever,daemon=True)
            thread.start()
            opener=build_opener(ProxyHandler({}))
            common={"X-Xukong-Key":server.token}
            def state():
                req=Request(server.origin+"/api/state",headers=common)
                with opener.open(req,timeout=2) as rsp:
                    return json.load(rsp)
            def take(draft):
                req=Request(server.origin+"/api/command",
                    json.dumps({"kind":"take_voice_draft","draftId":draft["voiceDraft"]["id"]}).encode(),
                    {**common,"Origin":server.origin,"Content-Type":"application/json"})
                try:
                    with opener.open(req,timeout=2) as rsp:
                        return {"status":rsp.status,"body":json.load(rsp)}
                except HTTPError as rsp:
                    with rsp:
                        return {"status":rsp.code,"body":json.load(rsp)}
            try:
                assert host._store_voice_draft("同一条虚构听写")
                a=state()
                assert host._store_voice_draft("同一条虚构听写")
                host.voice.busy=True
                sparse=state()
                if "voiceDraft" in sparse:
                    sparse=None
                else:
                    assert "voice" not in sparse
                host.voice.busy=False
                b=state()
                assert a["voiceDraft"]["id"] != b["voiceDraft"]["id"]
                assert a["voiceDraft"]["text"] == b["voiceDraft"]["text"]
                rejected=take(a)
                assert rejected=={"status":409,"body":{"ok":False}}
                assert state()["voiceDraft"]==b["voiceDraft"]
                accepted=take(b)
                assert accepted=={"status":200,"body":{"ok":True}}
                assert state()["voiceDraft"] is None
                assert host._store_voice_draft("同一条虚构听写")
                c=state()
                assert c["voiceDraft"]["id"] not in (a["voiceDraft"]["id"],b["voiceDraft"]["id"])
                assert host.snapshot()["taskId"] is None
                print(json.dumps({"a":a,"b":b,"c":c,"sparse":sparse,"accepted":accepted,"rejected":rejected},
                                 ensure_ascii=False))
            finally:
                server.shutdown()
                thread.join(3)


if __name__ == "__main__":
    main()
