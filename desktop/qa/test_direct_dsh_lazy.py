"""D-only lazy transport offline: actual private Unix socket and Host.

The paired process is the explicitly synthetic local fixture, not DSH.
No actual account/configuration/keys/profile, provider or hardware.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
from pathlib import Path
import secrets
import signal
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from desktop.assistant import Assistant,delegation
from desktop.assistant.direct_dsh_lazy import (
    DOnlyLaunchSelection,DOnlyPairLauncher,DshSetupCandidate,DshSetupSelection,LazyDshOwner,
    d_only_child_environment,discover_d_only_setup)
from desktop.assistant.dsh_reviewed_descriptor import reviewed_d_descriptor_sha256,D_ENDPOINT
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.assistant.persistent_interaction_consent import InteractionReceiver,InteractionScope
from desktop.qa.native_official_companion_text import CompanionHost
from desktop.qa import test_keyed_dsh_owner as original
from computer_engine.runtime.direct_first_provider import KEY_SLOT

DESCRIPTOR=dict(workspaceId="fixture-workspace",workspacePath="/fixture/选定目录",agentPreset="official-workbench",
                provider="deepseek-official",model="deepseek-flash",reasoningEffort="off",
                endpoint=D_ENDPOINT,configuration="b"*64)
SETUP=DshSetupSelection(DESCRIPTOR["workspaceId"],DESCRIPTOR["workspacePath"],DESCRIPTOR["agentPreset"])
CANDIDATE=DshSetupCandidate.from_descriptor(DESCRIPTOR)
FIXTURE=Path(__file__).with_name("d_only_python_peer_fixture.py")


def peer(test,digest=None,*,mode="valid",descriptor=None):
    root=Path(test.enterContext(tempfile.TemporaryDirectory(prefix="kdpy-"))).resolve()
    root.chmod(0o700)
    secret=secrets.token_hex(32)
    leader=subprocess.Popen([sys.executable,"-B",str(FIXTURE),str(root),secret,json.dumps(digest),
                json.dumps(descriptor or DESCRIPTOR,ensure_ascii=False),mode],
            start_new_session=True,env={"PATH":os.defpath,"LANG":"C.UTF-8"},
            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    link=OfficialDesktopLink(root,secret,leader,native_d_only=True,d_scope_sha256=digest)
    def cleanup():
        link.reset()
        try:os.killpg(leader.pid,signal.SIGTERM)
        except ProcessLookupError:pass
        try:leader.wait(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(leader.pid,signal.SIGKILL);leader.wait(timeout=3)
    test.addCleanup(cleanup)
    return link


def events(link):
    path=link.root/"synthetic-events.jsonl"
    if not path.exists():return []
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def payload_ops(link):
    return [e["op"] for e in events(link) if e["phase"]=="payload"]


def submission_scope():
    return dict(relation="new",profileRef="profile",projectRef=None,taskId="1"*32,revision=1,
        authorityEpoch=1,ownerGeneration=1,requestId="2"*32,goalHash=hashlib.sha256(b"fictional goal").hexdigest(),
        sessionId="session-"+"3"*32,createdAt=None,workspaceId=DESCRIPTOR["workspaceId"],
        workspacePath=DESCRIPTOR["workspacePath"],agentPreset=DESCRIPTOR["agentPreset"],provider=DESCRIPTOR["provider"],
        model=DESCRIPTOR["model"],reasoningEffort=DESCRIPTOR["reasoningEffort"],configuration=DESCRIPTOR["configuration"],prior=None)


class DOnlyWire(unittest.IsolatedAsyncioTestCase):
    async def test_metadata_setup_no_execution_no_old_first_or_legacy(self):
        link=peer(self)
        a=link.native_owner_access()
        self.assertFalse(link.listening_native);self.assertFalse(link.voice_preview);self.assertFalse(link.reserve())
        self.assertTrue(link.native_d_only)
        self.assertIsNone(link.wait_voice_provider())
        self.assertEqual(await discover_d_only_setup(a,SETUP,lambda:True),CANDIDATE)
        self.assertEqual(payload_ops(link),["status","describe-d"])
        blocked=await a.dispatch(submission_scope(),"fictional goal",lambda:True,
                                 admit=lambda _:self.fail("setup may not consume authority"))
        self.assertEqual(blocked["status"],"not_admitted")
        self.assertEqual(payload_ops(link),["status","describe-d"])
        with self.assertRaises(ValueError):list(a.first_stream({},configuration="x",owner_provider_name="x",max_tokens=1,
             system="",text="",current=lambda:True,admit=lambda:True))

    async def test_foreign_mode_or_digest_or_proof_before_any_payload_or_consume(self):
        for mode in ("legacy","wrong_digest","bad_proof"):
            with self.subTest(mode=mode):
                link=peer(self,CANDIDATE.digest,mode=mode)
                a=link.native_owner_access()
                blocked=await a.dispatch(submission_scope(),"fictional goal",lambda:True,
                                         admit=lambda _:self.fail("wrong ready consumed local authority"))
                self.assertEqual(blocked["status"],"not_admitted")
                self.assertEqual(payload_ops(link),[])
                self.assertTrue(events(link))

    async def test_exact_reviewed_scope_before_goal_and_unknown_after_payload(self):
        link=peer(self,CANDIDATE.digest,mode="drop_d");a=link.native_owner_access();scope=submission_scope()
        r=await a.dispatch(dict(scope,workspacePath="/other"),"fictional goal",lambda:True,
                           admit=lambda _:self.fail("wrong scope consumed"))
        self.assertEqual(r["status"],"not_admitted");self.assertEqual(events(link),[])
        admitted=[]
        r=await a.dispatch(scope,"fictional goal",lambda:True,
                           admit=lambda s:admitted.append(s) or s==scope)
        self.assertEqual(r,dict(status="unknown",session_ref=scope["sessionId"],proof=None))
        self.assertEqual(admitted,[scope]);self.assertEqual(payload_ops(link),["d"])
        self.assertFalse((link.root/"grant.json").exists());self.assertFalse((link.root/"bridge.sock").exists())

    async def test_selected_review_yields_only_own_existing_read_only_observation(self):
        from desktop.assistant.official_dsh_observation import SCOPE_FIELDS
        link=peer(self,CANDIDATE.digest,mode="hold_observe");access=link.native_owner_access()
        raw=dict(submission_scope(),endpoint=D_ENDPOINT,createdAt=12345,messageId="fixture-owned-original",insertionSeq=1)
        scope={k:raw[k] for k in SCOPE_FIELDS}
        task=asyncio.create_task(access.observe_d(scope,lambda:True))
        self.addCleanup(task.cancel)
        async with asyncio.timeout(4):
            while "d-status" not in payload_ops(link):await asyncio.sleep(.02)
        self.assertTrue(await asyncio.to_thread(access.yield_d_observation,lambda:True))
        self.assertEqual((await task)["status"],"unavailable")
        self.assertIsNotNone(await asyncio.to_thread(access.status,lambda:True))
        self.assertEqual(payload_ops(link),["d-status","status"])
        # Actual already-sent synthetic D is never displaced by another
        # review. No fake second Session, receipt or repeated dispatch.
        link2=peer(self,CANDIDATE.digest,mode="hold_d");access2=link2.native_owner_access()
        task=asyncio.create_task(access2.dispatch(submission_scope(),"fictional goal",lambda:True,admit=lambda _:True))
        async with asyncio.timeout(4):
            while "d" not in payload_ops(link2):await asyncio.sleep(.02)
        self.assertFalse(await asyncio.to_thread(access2.yield_d_observation,lambda:True))
        self.assertFalse(task.done())
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):await task
        self.assertEqual(payload_ops(link2),["d"])

    async def test_candidate_is_not_permission_or_live_status(self):
        calls=[]
        owner=LazyDshOwner(CANDIDATE,review_current=lambda _:True,launch=lambda *a:calls.append(a))
        self.addCleanup(owner.close)
        self.assertEqual(owner.candidate_configuration(),CANDIDATE.config)
        self.assertIsNone(owner.live_configuration())
        self.assertEqual(await owner.dispatch(submission_scope(),"fictional goal",lambda:True,admit=lambda _:True),
                         dict(status="not_admitted",session_ref=None,proof=None))
        self.assertEqual(calls,[])


class LazyOriginalHost(unittest.IsolatedAsyncioTestCase):
    prepare=original.KeyedDshOwner.prepare
    grant_current=original.KeyedDshOwner.grant_current
    target_current=original.KeyedDshOwner.target_current
    async def asyncSetUp(self):
        root=Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.profile=Assistant(root/"state.sqlite3")
        self.host=CompanionHost(self.profile,dsh=None,dsh_text_only=True,native_direct_only=True)
        # Generic existing D receiver scope, used only to prove original
        # Host/SQLite transport; future C3 D-enabled schema not minted here.
        from desktop.assistant.direct_listening_asr import direct_recipient
        from computer_engine.runtime.direct_first_provider import DirectFirstReceiver
        m=DirectFirstReceiver()
        self.scope=InteractionScope(direct_recipient(),InteractionReceiver(m.provider,m.endpoint,m.configuration),
                                    dsh_receiver=InteractionReceiver(DESCRIPTOR["provider"],D_ENDPOINT,DESCRIPTOR["configuration"]))
        self.native_owner=object()
        self.assertTrue(self.host.bind_native_interaction_consent(self.native_owner,selected=lambda:self.scope,
            ready=lambda _:True,os_permission=lambda _:True,start=lambda _:True,retire=lambda _:True,released=lambda _:True))
        self.consent=self.host._interaction_consent
        self.enterContext(patch("desktop.assistant.persistent_interaction_consent.present_native_interaction_scope",return_value=True))
        self.assertTrue(self.consent.enable(self.native_owner))
        self.granted={};self.counter=0;self.review=True;self.launches=[];self.jobs=[]
        def launch(digest,current):
            self.assertEqual(digest,CANDIDATE.digest);self.assertTrue(current())
            self.launches.append(peer(self,digest))
            return self.launches[-1]
        self.lazy=LazyDshOwner(CANDIDATE,review_current=lambda c:self.review and c==CANDIDATE,launch=launch)
        self.owner=self.lazy.original_owner(self.host,grant_current=self.grant_current,target_current=self.target_current,
             observation_current=lambda scope,stop=False:True,schedule=lambda job:self.jobs.append(asyncio.create_task(job)) or True)

    def candidate_current(self,t,claim):
        g=self.granted.get(t.binding.request_id)
        return g is not None and g[0] is t and g[1] is claim and self.grant_current(t)

    async def run_claim(self,t,c,*,current=None):
        return await self.lazy.run_claimed_target(self.owner,t,c,current or (lambda:self.grant_current(t)),
                                                 candidate_current=self.candidate_current)

    async def asyncTearDown(self):
        if self.jobs:await asyncio.gather(*self.jobs,return_exceptions=True)
        with self.host.lock:self.owner.retire_native_owned(self.profile,None)
        self.lazy.close();self.host.begin_shutdown()
        for x in getattr(self.profile,"_dsh_live_creators",{}).values():x.close()
        x=getattr(self.profile,"_dsh_live_creator",None)
        if x is not None:x.close()

    async def test_first_actual_d_claim_lazy_launch_then_original_session_cas_and_revise(self):
        # Dormant D candidate reads, repeated A/C checks, observations and
        # even a locally formed but not-wire D TargetClaim must never start.
        for _ in range(10):
            self.assertEqual(self.lazy.candidate_configuration(),CANDIDATE.config)
            self.assertIsNone(self.owner.configuration())
            self.assertEqual((await self.lazy.observe_d({},lambda:True))["status"],"unavailable")
        t,c=self.prepare("new","untrusted synthetic D",wire=False)
        self.assertEqual((await self.run_claim(t,c)).status,"not_admitted")
        self.assertEqual(self.launches,[])
        t,c=self.prepare("new","actual selected first D",wire=True)
        result=await self.run_claim(t,c)
        self.assertEqual(result.status,"submitted")
        self.assertEqual(len(self.launches),1);self.assertIsNone(self.host.dsh)
        link=self.launches[0];self.assertEqual(payload_ops(link),["status","describe-d","d"])
        prior=self.owner.prior_task(t.binding.task_id);self.assertIsNotNone(prior)
        self.assertEqual(prior.session_ref,result.session_ref)
        t2,c2=self.prepare("revise","correct same owned D",prior,wire=True)
        result2=await self.run_claim(t2,c2)
        self.assertEqual(result2.status,"submitted");self.assertEqual(result2.session_ref,result.session_ref)
        self.assertEqual(len(self.launches),1)
        ds=[e for e in events(link) if e["phase"]=="payload" and e["op"]=="d"]
        self.assertEqual(len(ds),2)
        self.assertEqual((ds[0]["taskId"],ds[1]["taskId"]),(t.binding.task_id,t.binding.task_id))
        self.assertEqual([e["revision"] for e in ds],[1,2])
        self.assertEqual(len({e["sessionId"] for e in ds}),1)
        with sqlite3.connect(self.profile.path) as db:
            rows=db.execute("SELECT task_id,revision,session_ref,state,proof FROM dsh_official_first_submission ORDER BY revision").fetchall()
        self.assertEqual([(r[0],r[1],r[2],r[3]) for r in rows],
                         [(t.binding.task_id,1,result.session_ref,"submitted"),(t.binding.task_id,2,result.session_ref,"submitted")])

    async def test_withdrawn_review_or_unclaimed_or_stale_d_never_launch(self):
        t,c=self.prepare("new","first D",wire=True)
        self.review=False
        self.assertEqual((await self.run_claim(t,c)).status,"not_admitted")
        self.assertEqual(self.launches,[])
        self.review=True
        self.assertEqual((await self.run_claim(t,c,current=lambda:False)).status,"not_admitted")
        self.assertEqual(self.launches,[])
        self.granted.clear()
        self.assertEqual((await self.run_claim(t,c)).status,"not_admitted")
        self.assertEqual(self.launches,[])

    async def test_cancelled_lazy_launch_keeps_exact_owner_without_replay(self):
        import threading
        entered=threading.Event();release=threading.Event();current=True
        def launch(digest,still_current):
            self.assertTrue(still_current());entered.set()
            self.assertTrue(release.wait(2))
            # Mimic crossing the actual owned process launch boundary
            # before local task withdrawal. No real official app launched.
            link=peer(self,digest);self.launches.append(link);return link
        self.lazy._launch=launch
        t,c=self.prepare("new","withdraw at startup",wire=True)
        task=asyncio.create_task(self.run_claim(t,c,current=lambda:current))
        try:
            self.assertTrue(await asyncio.to_thread(entered.wait,2))
            current=False;task.cancel()
            with self.assertRaises(asyncio.CancelledError):await task
        finally:release.set()
        await asyncio.wait_for(asyncio.shield(self.lazy._launch_job),3)
        await asyncio.sleep(0)
        self.assertEqual(len(self.launches),1)
        self.assertEqual(payload_ops(self.launches[0]),[])
        self.assertIsNone(delegation.native_owned(self.profile,None,t.binding.task_id))
        t2,c2=self.prepare("new","later explicit D",wire=True)
        result=await self.run_claim(t2,c2)
        self.assertEqual(result.status,"submitted");self.assertEqual(len(self.launches),1)
        self.assertEqual(payload_ops(self.launches[0]),["status","describe-d","d"])

    async def test_actual_descriptor_mismatch_no_session_or_second_launch(self):
        # A positively signed *different* current official descriptor
        # cannot silently widen the reviewed candidate.
        bad=dict(DESCRIPTOR,model="deepseek-v4-pro")
        def launch(digest,current):
            link=peer(self,digest,descriptor=bad);self.launches.append(link);return link
        self.lazy._launch=launch
        t,c=self.prepare("new","first D",wire=True)
        self.assertEqual((await self.run_claim(t,c)).status,"not_admitted")
        self.assertEqual(len(self.launches),1)
        self.assertNotIn("d",payload_ops(self.launches[0]))
        self.assertIsNone(self.owner.configuration())
        self.assertIsNone(delegation.native_owned(self.profile,None,t.binding.task_id))
        t2,c2=self.prepare("new","second explicit D",wire=True)
        self.assertEqual((await self.run_claim(t2,c2)).status,"not_admitted")
        self.assertEqual(len(self.launches),1)
        self.assertNotIn("d",payload_ops(self.launches[0]))


class DOnlyLaunchEnvironment(unittest.TestCase):
    def test_artifact_selection_is_dormant_env_never_inherits_direct_key(self):
        root=Path("/synthetic/runtime")
        s=DOnlyLaunchSelection(Path("/synthetic/official.AppImage"),Path("/synthetic/official-home"),root,"x11")
        pair_id="1"*32
        with patch("desktop.assistant.direct_dsh_lazy._rc1_image_current",side_effect=AssertionError("eager AppImage read")):
            launcher=DOnlyPairLauncher(s,normal_exit_current=lambda:False)
            self.assertIsNone(launcher._link)
        env=d_only_child_environment(s,root/("kouwen-dsh-"+pair_id),pair_id,"2"*64,CANDIDATE.digest,
            {"XDG_RUNTIME_DIR":str(root),"DISPLAY":":fictional",KEY_SLOT:"synthetic-not-real",
             "DEEPSEEK_API_KEY":"synthetic-not-real","DSH_KOUWEN_NATIVE_LISTENING":"1","PATH":"/usr/bin"})
        self.assertNotIn(KEY_SLOT,env);self.assertNotIn("DEEPSEEK_API_KEY",env)
        self.assertNotIn("DSH_KOUWEN_NATIVE_LISTENING",env)
        self.assertEqual(env["DSH_KOUWEN_D_SCOPE_SHA256"],CANDIDATE.digest)
        self.assertEqual(env["DSH_KOUWEN_NATIVE_D_ONLY"],"1")
        with patch("desktop.assistant.direct_dsh_lazy.subprocess.Popen",side_effect=AssertionError("not authorized")):
            self.assertIsNone(launcher.launch(CANDIDATE.digest,lambda:False))
        # Verified against the actual JS RC1 bridge's JSON.stringify
        # descriptor hash (including non-ASCII path).
        self.assertEqual(CANDIDATE.digest,"87b9bdaf65cf6bab0a1404f75a47a5cd52893855d5ac67346496ac3a69b8564b")
        self.assertNotEqual(reviewed_d_descriptor_sha256(dict(DESCRIPTOR,workspacePath="/another")),CANDIDATE.digest)
        self.assertIsNone(reviewed_d_descriptor_sha256(dict(DESCRIPTOR,rawAudio="not allowed")))


if __name__=="__main__":unittest.main()
