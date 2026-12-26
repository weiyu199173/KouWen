"""Exact ordinary pair and actual official LLM software over owned AF_UNIX.

No real provider, files from another profile, GUI, microphone or Agent/Session.
"""
import os
import json
import hashlib
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import tempfile
import threading
import time
import unittest
from .root_intent import RootIntent
from .official_ordinary_link import OfficialOrdinaryLink
from .official_root_model import OfficialRootModelLink


class ActualCarrier(unittest.TestCase):
    def test_original_pair_two_turns_and_cancel(self):
        modules = os.environ.get("KOUWEN_ROOT_ALPHA2_FIXTURE")
        if not modules or not Path(modules).is_dir() or not shutil.which("node"):
            self.skipTest("locked public official model fixture unavailable")
        with tempfile.TemporaryDirectory(prefix="kw-root-model-") as tmp:
            root = Path(tmp).resolve()
            try:
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                    s.bind(str(root/"probe.sock"))
                (root/"probe.sock").unlink()
            except PermissionError:
                self.skipTest("isolated environment does not allow AF_UNIX")
            secret = secrets.token_hex(32)
            script = Path(__file__).resolve().parents[2]/"packages/dsh-ordinary/root-model-carrier-official-fixture.mjs"
            # Node child, not leader: use the original physical peer test.
            process = subprocess.Popen(
                ["/bin/sh","-c",'node "$1" "$2" "$3" & wait', "fixture",str(script),modules,str(root)],
                start_new_session=True,env={"PATH":os.environ["PATH"],"FICTIONAL_ROOT_TEST_SECRET":secret},
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            try:
                ordinary = OfficialOrdinaryLink(root,secret,process,fixture=True)
                link = OfficialRootModelLink(ordinary)
                end = time.monotonic()+10
                while not link.available() and process.poll() is None and time.monotonic()<end:
                    time.sleep(.02)
                self.assertTrue(link.available())
                first = RootIntent("1"*24,"fictional first")
                r = link.run(first,lambda:True)
                self.assertEqual(first.parse(r.get("text")).message,"虚构第一次答复")
                self.assertEqual(link.run(first,lambda:True)["status"],"not_admitted")
                second = RootIntent("2"*24,"fictional second",history=(("user","fictional first"),))
                r = link.run(second,lambda:True)
                self.assertEqual(second.parse(r.get("text")).message,"虚构第二次答复")
                self.assertFalse(ordinary.used)
                # Real private carrier + actual official configured LLM
                # software: an ordinary control question during permission
                # setup must not discard the old unclaimed desktop proposal.
                from .session import Assistant
                from . import delegation
                profile=Assistant(root/"state.sqlite3")
                initial=RootIntent("4"*24,"fictional visual initial",visual=True)
                proposed=initial.parse(link.run(initial,lambda:True).get("text"))
                self.assertEqual(proposed.kind,"visual")
                task=delegation.start(profile,None,proposed.goal)
                hashed=lambda t:hashlib.sha256(t.encode()).hexdigest()
                control=(initial.request_id,hashed(initial.text),hashed(task.goal),task.task_id,task.revision)
                try:
                    q=RootIntent("5"*24,"fictional visual control question",task=task,task_state="active",share_task=True,visual=True,visual_control=control)
                    self.assertNotIn("visualControl",q.wire()["payload"])
                    self.assertEqual(q.parse(link.run(q,lambda:True).get("text")).message,"fictional ordinary question answered")
                    new=RootIntent("6"*24,"fictional visual control tries new",task=task,task_state="active",share_task=True,visual=True,visual_control=control)
                    self.assertEqual(new.parse(link.run(new,lambda:True).get("text")).kind,"visual")
                    old_claim=dict(rootRequestId=control[0],inputHash=control[1],goalHash=control[2],taskId=task.task_id,revision=1,ordinal=1)
                    replacement={**old_claim,"rootRequestId":new.request_id,"inputHash":hashed(new.text),"goalHash":hashed("fictional unauthorized replacement")}
                    (root/"fixture-visual-claim.json").write_text(json.dumps(dict(prior=old_claim,replacement=replacement)))
                    until=time.monotonic()+5
                    result=root/"fixture-visual-claim-result.json"
                    while not result.exists() and time.monotonic()<until:time.sleep(.02)
                    self.assertEqual(json.loads(result.read_text()),dict(prior=True,replacement=False))
                finally:delegation.revoke(profile,task)
                holder = []
                live = threading.Event();live.set()
                turn = threading.Thread(target=lambda:holder.append(link.run(RootIntent("3"*24,"fictional hold"),live.is_set)))
                turn.start()
                until = time.monotonic()+8
                while not (root/"fixture-model-entered").exists() and time.monotonic()<until:
                    time.sleep(.02)
                self.assertTrue((root/"fixture-model-entered").exists())
                live.clear();turn.join(5)
                self.assertFalse(turn.is_alive())
                self.assertEqual(holder,[{"kind":"root-model-text","status":"unknown"}])
                until=time.monotonic()+5
                while not (root/"fixture-model-aborted").exists() and time.monotonic()<until:
                    time.sleep(.02)
                self.assertTrue((root/"fixture-model-aborted").exists())
                self.assertTrue(link.available())
                self.assertFalse(ordinary.used)
                self.assertFalse((root/"root-model-grant.json").exists())
                self.assertFalse((root/"root-model.sock").exists())
            finally:
                if process.poll() is None:
                    os.killpg(process.pid,signal.SIGTERM)
                    process.wait(5)
