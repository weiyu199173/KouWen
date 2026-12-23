"""Actual original Host/native entry + locked official Team against loopback.
Only the graphical caller is replaced for this cloud test; no real API or IO.
"""
import shutil
import os
import signal
import time
from pathlib import Path
from unittest import TestCase, mock, skipUnless

from desktop import host
from desktop.native import test_linux_dsh_text as text_tests
from desktop.assistant.dsh import DshGateway
from desktop.qa import native_dsh_team_loopback as qa

SDK=text_tests.SDK


class TeamNative(TestCase):
    request=text_tests.LinuxNativeText.request
    finish=text_tests.LinuxNativeText.finish

    def setUp(self):
        node=shutil.which("node")
        self.node_root=str(Path(node).resolve().parents[1]) if node else None

    def test_team_factory_requires_fixture_native_and_never_falls_back_to_ordinary_worker(self):
        for config in (dict(key="not-a-test-key",native_text_only=True),
                       dict(key="offline-fixture",native_text_only=False),
                       dict(key="offline-fixture",native_text_only=True,fixture_port=21)):
            with self.subTest(config=config),self.assertRaises(ValueError):
                DshGateway(team_fixture=True,**config)
        gateway=DshGateway("offline-fixture",native_text_only=True,team_fixture=True)
        with self.assertRaises(RuntimeError):
            gateway._start()
        normal=DshGateway("offline-fixture",native_text_only=True,fixture_port=21)
        with self.assertRaises(ValueError):
            normal.ask("local","a"*24,"synthetic",lambda:True,task_id="a"*32,revision=1,current=lambda:True,
                       team_turn=1,on_team_progress=lambda _:None)

    def run_scenario(self,mode):
        checked=[]
        def runner(server):
            before=self.request(server)
            self.assertIs(before["dshTeamMode"],True)
            self.assertEqual(before["dshTextReceiver"],"local_fixture")
            self.assertNotIn("dshTeamTurn",before)
            self.assertFalse(server.core._pet_preview.enabled)
            self.assertIsNone(server.core.voice)
            self.assertIsNone(server.core.executor)
            self.request(server,"text",expected=409,text="DSH "+qa.GOAL,dshTeamTurn={"fake":True})
            self.request(server,"text",expected=409,text="DSH 未获接纳的测试文字")
            self.assertFalse(server.core.dsh.owned)
            receipt=self.request(server,"text",text="DSH "+qa.GOAL)
            owner={**receipt["dshDisplay"],"turn":receipt["dshTextTurn"]}
            projections=[]
            end=time.monotonic()+20
            while time.monotonic()<end:
                state=self.request(server)
                t=state.get("dshTeamTurn")
                if t:
                    self.assertEqual({k:t[k] for k in owner},owner)
                    self.assertNotIn("QA_PARENT",repr(t));self.assertNotIn("title",repr(t))
                    projections.append(t)
                if mode=="hold" and Path(str(server.core.dsh.report_path)+".held").exists():
                    self.assertTrue(t and t["status"]=="observing")
                    self.assertEqual(len(t["children"]),2)
                    self.assertTrue(all(row["status"]=="in_progress" for row in t["teamTasks"]))
                    self.request(server,"dsh_stop",**receipt["dshDisplay"])
                    state=self.finish(server)
                    self.assertNotIn("dshTeamTurn",state)
                    self.assertNotIn("dshTextTurn",state)
                    self.assertNotEqual(state.get("replySource"),"dsh_text_reply")
                    break
                if state["phase"] in ("done","error") and not state.get("replyRefreshPending"):
                    self.assertNotEqual(mode,"hold",state)
                    self.assertEqual(t["status"],"fixture-complete" if mode in ("complete","generic") else "incomplete")
                    self.assertEqual(len(t["children"]),2)
                    self.assertEqual(len(t["teamTasks"]),2)
                    self.assertFalse(state["receiptCurrent"]);self.assertIsNone(state["taskId"])
                    self.assertNotIn("dshPreview",state)
                    self.assertEqual([row["sequence"] for row in t["events"]],list(range(1,len(t["events"])+1)))
                    self.assertEqual(t["events"][-1]["stage"],"root_complete" if mode in ("complete","generic") else "root_incomplete")
                    self.assertEqual(state["replySource"],"dsh_text_reply" if mode in ("complete","generic") else "dsh_text_failed")
                    self.assertIn("task_update",[event["stage"] for event in t["events"]])
                    if mode in ("complete","generic"):
                        self.assertTrue(all(row["status"]=="completed" for row in t["teamTasks"]))
                        self.assertTrue(all(row["state"]=="settled" for row in t["children"]))
                    elif mode=="failure":
                        self.assertEqual(sum(row["status"]=="completed" for row in t["teamTasks"]),1)
                        self.assertEqual(sum(row["state"]=="failed" for row in t["children"]),1)
                    break
                time.sleep(.025)
            else:self.fail("No bounded Team outcome")
            self.assertTrue(any(t["status"]=="observing" for t in projections))
            self.assertEqual(len(server.core.dsh.owned),1)
            # The isolated fixture will not start another root (or acquire devices).
            self.request(server,"text",expected=409,text="DSH "+qa.GOAL)
            self.request(server,"dsh_preview_prepare",expected=409,**receipt["dshDisplay"])
            self.assertEqual(len(server.core.dsh.owned),1)
            checked.append(mode)

        with mock.patch.object(host,"_prepare_native",return_value=runner):
            self.assertEqual(qa.run(self.node_root,seconds=30,mode=mode),0)
        self.assertEqual(checked,[mode])

    @skipUnless(SDK.is_dir() and shutil.which("node"),"install pinned SDK")
    def test_actual_official_two_child_team_original_host_complete(self):
        self.run_scenario("complete")

    @skipUnless(SDK.is_dir() and shutil.which("node"),"install pinned SDK")
    def test_actual_official_two_child_team_original_host_partial_failure(self):
        self.run_scenario("failure")

    @skipUnless(SDK.is_dir() and shutil.which("node"),"install pinned SDK")
    def test_actual_official_two_child_team_original_host_stops_held_children(self):
        self.run_scenario("hold")

    @skipUnless(SDK.is_dir() and shutil.which("node"),"install pinned SDK")
    def test_actual_official_tree_budget_denial_stays_incomplete(self):
        self.run_scenario("budget")

    @skipUnless(SDK.is_dir() and shutil.which("node"),"install pinned SDK")
    def test_actual_generic_official_runner_through_original_host(self):
        self.run_scenario("generic")

    @skipUnless(SDK.is_dir() and shutil.which("node"),"install pinned SDK")
    def test_forced_stop_kills_owned_worker_group_and_actual_sdk_child(self):
        # Cloud only, own isolated synthetic receiver and actual SDK.
        # The receiver itself is in the worker: no claim about a separate
        # remote connection after its death, only observed process cleanup.
        observed=[]
        def runner(server):
            receipt=self.request(server,"text",text="DSH "+qa.GOAL)
            end=time.monotonic()+20
            while time.monotonic()<end:
                if Path(str(server.core.dsh.report_path)+".held").exists():
                    break
                time.sleep(.025)
            else:self.fail("Two held child streams not observed")
            worker=server.core.dsh.owned[0]
            pid=worker.pid
            self.assertEqual(os.getpgid(pid),pid)
            # This cloud kernel does not expose task/children. Read only
            # numerical ppid/pgrp from proc stat and retain actual children
            # of our already-verified private group, not unrelated metadata.
            owned=[]
            for candidate in Path("/proc").iterdir():
                if not candidate.name.isdecimal():continue
                try:
                    fields=(candidate/"stat").read_text().rsplit(")",1)[1].split()
                    if int(fields[1])==pid and int(fields[2])==pid:owned.append(int(candidate.name))
                except (OSError,IndexError,ValueError):continue
            self.assertTrue(owned)
            self.assertTrue(all(os.getpgid(child)==pid for child in owned))
            # Simulate the known worker being unresponsive to graceful EOF.
            os.kill(pid,signal.SIGSTOP)
            try:
                self.request(server,"dsh_stop",**receipt["dshDisplay"])
                state=self.finish(server)
                self.assertNotIn("dshTeamTurn",state)
                self.assertNotEqual(state.get("replySource"),"dsh_text_reply")
                self.assertEqual(worker.wait(timeout=4),-signal.SIGKILL)
                until=time.monotonic()+3
                def alive(child):
                    try:return Path(f"/proc/{child}/stat").read_text().rsplit(")",1)[1].split()[0]!="Z"
                    except FileNotFoundError:return False
                while time.monotonic()<until and any(alive(child) for child in owned):time.sleep(.02)
                self.assertFalse(any(alive(child) for child in owned))
                observed.append(len(owned))
            finally:
                if worker.poll() is None:
                    os.killpg(pid,signal.SIGKILL);worker.wait(timeout=3)
        with mock.patch.object(host,"_prepare_native",return_value=runner):
            # An intentionally force-killed worker is not a clean QA result.
            self.assertEqual(qa.run(self.node_root,seconds=30,mode="hold"),2)
        self.assertTrue(observed and observed[0]>0)
