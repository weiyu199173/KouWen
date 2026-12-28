import os,threading,unittest,subprocess,sys,time
from collections import Counter
from types import SimpleNamespace
from unittest.mock import patch
from .native_first_resources import RootResources,ROLES,PHASES
from .native_orb_perf_measure import Proc

class RootSamples(unittest.TestCase):
    def fixture(self):
        s=RootResources.__new__(RootResources)
        s.pages=4096;s.hz=100;s.stop=threading.Event();s._guard=threading.Lock()
        s._fixed={};s._prev={};s._samples={};s._counts=Counter()
        return s
    def test_no_unknown_process_or_cross_phase_or_reused_identity(self):
        s=self.fixture();pid=os.getpid();child=SimpleNamespace(pid=23,returncode=None)
        phase="hostFirstBusy";s._state=lambda:(phase,{"host":None,"officialRoot":child})
        ticks=[100];born=[17]
        def stat(p):
            if p==pid:return Proc(pid,1,5,6,ticks[0],256)
            self.assertEqual(p,23);return Proc(23,pid,23,born[0],ticks[0],512)
        with patch("desktop.qa.native_first_resources._stat",side_effect=stat),patch(
            "desktop.qa.native_first_resources.time.monotonic_ns",side_effect=[1,2_000_000_001,4_000_000_001,6_000_000_001]):
            s.sample();ticks[0]+=50;s.sample()
            phase="captureOpenNoFirst";ticks[0]+=500;s.sample()
            born[0]+=1;ticks[0]+=100;s.sample()
        out=s.finish();d=out["sampledState"]
        self.assertEqual(out["coverage"],"owned-roots-only-not-total")
        self.assertEqual(d["hostFirstBusy"]["officialRoot"]["cpuOneCorePct"]["p50"],25)
        self.assertEqual(d["hostFirstBusy"]["host"]["rssMiB"]["p95"],1)
        self.assertEqual(d["captureOpenNoFirst"]["officialRoot"]["observed"],1)
        self.assertIsNone(d["captureOpenNoFirst"]["officialRoot"]["cpuOneCorePct"])
        self.assertIsNone(d["hostFirstBusy"]["nativeRoot"]["rssMiB"])
        self.assertNotIn("pid",str(out));self.assertEqual(set(d),set(PHASES))
    @unittest.skipUnless(sys.platform=="linux","Linux procfs only")
    def test_actual_private_child_and_host_roots_no_children_adopted(self):
        process=subprocess.Popen([sys.executable,"-I","-c","import time;print(1,flush=True);time.sleep(20)"],
                                 start_new_session=True,stdout=subprocess.PIPE)
        try:
            c=SimpleNamespace(dsh=SimpleNamespace(process=process),lock=threading.RLock(),
                              _native_first_application=None,_listening_fixture=None)
            self.assertEqual(process.stdout.readline(),b"1\n")   # child has reached Python, not still exec-ing
            m=RootResources(c,process)
            m.sample();time.sleep(.03);m.sample()
            view=m.finish()["sampledState"]["noOpenCaptureOrFirst"]
            self.assertEqual(view["officialRoot"]["observed"],2)
            self.assertEqual(view["host"]["observed"],2)
            self.assertGreater(view["officialRoot"]["rssMiB"]["p50"],0)
            self.assertEqual(view["officialRoot"]["cpuOneCorePct"]["n"],1)
            self.assertIsNone(view["brainRoot"]["cpuOneCorePct"])
        finally:process.terminate();process.wait(timeout=3);process.stdout.close()
