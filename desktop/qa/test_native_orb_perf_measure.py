"""Pure counters and actual own synthetic subprocess only; no GUI or provider."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import time
import unittest

from desktop.qa.native_orb_perf_measure import (
    OwnedPetCounters, TreeSample, _decode_metric, frame_delta, gpu_sensors,
    parse_proc_stat, summarize, _stat, _children, _PROC,
)


class OrbPerfCounters(unittest.TestCase):
    def test_proc_stat_comm_delimiter_and_fields(self):
        fields = ["S"] + ["0"] * 40
        for index,value in ((1,7),(3,19),(11,125),(12,25),(19,300),(21,42)):
            fields[index]=str(value)
        row = parse_proc_stat("19 (synthetic ) name) "+" ".join(fields),19)
        self.assertEqual((row.parent,row.session,row.start,row.ticks,row.rss_pages),(7,19,300,150,42))
        self.assertRaises(ValueError,parse_proc_stat,"20 (other) S",19)

    def test_exact_counter_delta_and_churn_not_exact(self):
        mib=1024**2
        a=TreeSample(10,{(1,5):100,(2,7):30},10*mib,4000,True)
        b=TreeSample(11,{(1,5):130,(2,7):50},12*mib,5000,True)
        r=summarize([a,b],100)
        self.assertEqual(r["ownObservedStableCpuOneCorePct"],50)
        self.assertEqual(r["ownRSSSumMedianMiB"],11)
        self.assertEqual(r["coverage"],"stableObserved")
        c=TreeSample(11,{(1,5):130,(2,8):20},12*mib,None,True)
        r=summarize([a,c],100)
        self.assertEqual(r["ownCpuOneCorePctLowerBound"],30)
        self.assertIsNone(r["ownObservedStableCpuOneCorePct"])
        self.assertIsNone(r["ownPSSSumMedianMiB"])
        self.assertEqual(r["coverage"],"churnObserved")
        d=TreeSample(12,{},None,None,False)
        r=summarize([a,d],100)
        self.assertEqual(r["coverage"],"unknown")
        self.assertIsNone(r["ownRSSSumPeakMiB"])

    def test_same_metric_generation_no_fabricated_presentation(self):
        a=dict(status="ready",renderer="hardware",webgl2=True,draws=12,callbacks=15,elapsedMs=1000)
        b=dict(a,draws=22,callbacks=30,elapsedMs=2000)
        r=frame_delta(a,b)
        self.assertEqual(r["drawsPerSecond"],10)
        self.assertIsNone(r["presentationFPS"])
        for bad in [dict(b,renderer="software"),dict(b,webgl2=False),
                    dict(b,draws=5),dict(b,draws=True),dict(b,raw="sensitive"),dict(b,status="fallback")]:
            self.assertIsNone(frame_delta(a,bad))
        self.assertEqual(_decode_metric(b'{"schema":1,"kind":"orb_metrics","stage":"baseline","status":"ready","renderer":"canvas2d","webgl2":false,"draws":1,"callbacks":1,"elapsedMs":1}')[0],"baseline")
        self.assertRaises(ValueError,_decode_metric,b'{"kind":"orb_metrics","schema":2,"stage":"baseline"}')

    def test_missing_sensors_null_not_cpu_fan_guess(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            self.assertEqual(gpu_sensors(p),{"tempMilliC":None,"fanRPM":None})
            d=p/"card0"/"device"/"hwmon"/"hwmon0";d.mkdir(parents=True)
            (d/"temp1_input").write_text("51234")
            (d/"fan1_input").write_text("1234")
            (d/"temp2_input").write_text("bad")
            r=gpu_sensors(p)
            self.assertEqual(r["tempMilliC"],{"channels":1,"min":51234,"max":51234})
            self.assertEqual(r["fanRPM"],{"channels":1,"min":1234,"max":1234})

    def test_synthetic_proc_tree_exact_members_and_foreign_generation(self):
        with tempfile.TemporaryDirectory() as tmp, subprocess.Popen(
                [sys.executable,"-c","import time;time.sleep(.35)"],start_new_session=True) as p:
            proc=Path(tmp);child=99991
            def make(pid,parent,session,start,threads):
                q=proc/str(pid);q.mkdir(exist_ok=True)
                fields=["S"]+["0"]*40
                for index,value in ((1,parent),(3,session),(11,5),(12,5),(19,start),(21,3)):
                    fields[index]=str(value)
                (q/"stat").write_text(str(pid)+" (synthetic) "+" ".join(fields))
                t=q/"task"/str(pid);t.mkdir(parents=True,exist_ok=True)
                (t/"children").write_text(" ".join(map(str,threads)))
                (q/"smaps_rollup").write_text("Pss: 4 kB\n")
            make(p.pid,os.getpid(),p.pid,123,[child])
            make(child,p.pid,p.pid,12345,[])
            sampler=OwnedPetCounters(p,proc=proc)
            a=sampler.sample()
            self.assertTrue(a.complete)
            self.assertEqual(set(a.ticks),{(p.pid,123),(child,12345)})
            self.assertEqual(a.pss_kib,8)
            make(child,99,99,12346,[])
            b=sampler.sample()
            self.assertFalse(b.complete)
            self.assertEqual(set(b.ticks),{(p.pid,123)})
            self.assertIsNone(summarize([a,b])["ownObservedStableCpuOneCorePct"])

    def test_actual_own_child_tree_and_unrelated_session_rejection(self):
        # Two short-lived Python processes, no network/device/file content.
        snippet = "import subprocess,sys,time; c=subprocess.Popen([sys.executable,'-c','import time;time.sleep(2)']);time.sleep(.65);c.terminate();c.wait()"
        with subprocess.Popen([sys.executable,"-c",snippet],start_new_session=True,
                              stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as p:
            observer=OwnedPetCounters(p)
            time.sleep(.2)
            a=observer.sample();time.sleep(.1);b=observer.sample()
            self.assertIn(p.pid,{i[0] for i in b.ticks})
            try:
                kids=_children(p.pid,_PROC)
            except (OSError,ValueError):
                # This cloud kernel may not expose per-thread children.
                # Explicitly test conservative failure, not a fake 2-process
                # success or general process scan.
                self.assertFalse(a.complete or b.complete)
                self.assertEqual(summarize([a,b])["coverage"],"unknown")
                self.assertIsNone(summarize([a,b])["ownObservedStableCpuOneCorePct"])
                print("actual child enumeration unavailable; root observation only")
            else:
                self.assertEqual(len(kids),1)
                self.assertEqual(len(b.ticks),2)
                self.assertEqual(summarize([a,b])["coverage"],"stableObserved")
                self.assertTrue(a.complete and b.complete)
        with subprocess.Popen([sys.executable,"-c","pass"],stdin=subprocess.DEVNULL) as p:
            self.assertRaises((ValueError,OSError),OwnedPetCounters,p)


if __name__=="__main__":
    unittest.main()
