"""Real Node publication and real Python read of synthetic local visual files."""
import json,os,subprocess,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.qa import native_official_companion_text as native
from desktop.assistant.official_appearance import read_official_appearance,appearance_value

VALUE=dict(translucency=85,intensity=100,reduce=False,follow=True,size=100,flow=100,range=100,rate=100)
ROOT=Path(__file__).resolve().parents[2]

class OfficialAppearanceTest(unittest.TestCase):
    def publish(self,root,value):
        script="import {publishAppearance} from './packages/dsh-appearance-settings/appearance-file.mjs';console.log(publishAppearance(process.argv[1],JSON.parse(process.argv[2])));"
        return subprocess.run(["node","--input-type=module","-e",script,str(root),json.dumps(value)],
                              cwd=ROOT,check=True,capture_output=True,text=True,timeout=5).stdout.strip()=="true"

    def test_four_field_backward_compatibility_and_optional_ranges(self):
        old={k:VALUE[k] for k in ("translucency","intensity","reduce","follow")}
        self.assertEqual(appearance_value(old),old)
        self.assertEqual(appearance_value(VALUE),VALUE)
        self.assertIsNone(appearance_value({**VALUE,"size":136}))
        self.assertIsNone(appearance_value({**VALUE,"rate":True}))

    def test_real_node_atomic_publish_and_real_python_read(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);parent=root/"kouwen";parent.mkdir(mode=0o755)
            self.assertIsNone(read_official_appearance(root))
            self.assertTrue(self.publish(root,VALUE))
            directory=parent/"appearance";target=directory/"accepted.json"
            self.assertEqual(parent.stat().st_mode&0o777,0o755)
            self.assertEqual(directory.stat().st_mode&0o777,0o700)
            self.assertEqual(target.stat().st_mode&0o777,0o600)
            self.assertEqual(read_official_appearance(root),VALUE)
            newer={**VALUE,"intensity":145,"translucency":0,"reduce":True}
            self.assertTrue(self.publish(root,newer))
            self.assertEqual(read_official_appearance(root),newer)
            self.assertEqual({p.name for p in directory.iterdir()},{"accepted.json"})
            self.assertFalse(self.publish(root,{**VALUE,"mic":True}))
            self.assertEqual(read_official_appearance(root),newer)

    def test_original_safe_read_denies_unknown_and_linked_or_insecure_cache(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);directory=root/"kouwen"/"appearance";directory.mkdir(parents=True,mode=0o700)
            target=directory/"accepted.json"
            for raw in (b'{"translucency":85,"translucency":99,"intensity":100,"reduce":false,"follow":true}',
                    json.dumps({**VALUE,"intensity":146}).encode(),json.dumps({**VALUE,"follow":"yes"}).encode(),
                    json.dumps({**VALUE,"allowInput":True}).encode(),b'x'*257):
                target.write_bytes(raw);target.chmod(0o600);self.assertIsNone(read_official_appearance(root))
            target.write_text(json.dumps(VALUE));target.chmod(0o644);self.assertIsNone(read_official_appearance(root))
            target.chmod(0o600)
            other=directory/"other";os.link(target,other);self.assertIsNone(read_official_appearance(root))
            self.assertFalse(self.publish(root,VALUE));other.unlink()
            target.unlink();other.write_text(json.dumps(VALUE));other.chmod(0o600);target.symlink_to(other)
            self.assertIsNone(read_official_appearance(root));self.assertFalse(self.publish(root,VALUE))
            self.assertEqual(json.loads(other.read_text()),VALUE)
            target.unlink();directory.chmod(0o755)
            self.assertFalse(self.publish(root,VALUE));self.assertIsNone(read_official_appearance(root))
            self.assertEqual(appearance_value({**VALUE,"translucency":True}),None)


    def test_actual_paired_host_snapshots_publish_only_valid_current_cosmetics(self):
        # No official application, model or device: exact original Host and
        # link with a synthetic inert process; actual publisher/reader files.
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);data=root/"data";data.mkdir(mode=0o700)
            pair=root/"pair";pair.mkdir(mode=0o700)
            link=OfficialDesktopLink(pair,"a"*64,object())
            host=native.CompanionHost(Assistant(root/"profile.sqlite3"),dsh=link,dsh_text_only=True,
                                      canonical_workbench=True,appearance_data_root=data)
            with patch.object(native,"_canonical_workbench_available",return_value=True), \
                 patch.object(native.subprocess,"run",wraps=subprocess.run) as run:
                self.assertNotIn("officialAppearance",host.snapshot())
                self.assertEqual(run.call_count,0)
                self.assertTrue(self.publish(data,VALUE))
                self.assertEqual(host.snapshot(native=True)["officialAppearance"],VALUE)
                self.assertTrue(host.snapshot()["officialWorkbench"]["available"])
                newer={**VALUE,"translucency":35,"follow":False}
                self.assertTrue(self.publish(data,newer))
                self.assertEqual(host.snapshot()["officialAppearance"],newer)
                self.assertEqual(run.call_count,2) # only actual Node publisher
                target=data/"kouwen"/"appearance"/"accepted.json"
                target.write_text(json.dumps({**newer,"mic":True}))
                self.assertNotIn("officialAppearance",host.snapshot())
                target.unlink()
                self.assertNotIn("officialAppearance",host.snapshot())
                self.assertFalse(link.used)
                self.assertEqual(link.model_posts,0)
                self.assertEqual(run.call_count,2)
            host.begin_shutdown()

    def test_unpaired_or_fixture_never_reads_cache_and_shutdown_during_read_withholds(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);data=root/"data";data.mkdir(mode=0o700)
            self.assertTrue(self.publish(data,VALUE))
            for fixture,enabled in ((True,True),(False,False)):
                with self.subTest(fixture=fixture,enabled=enabled):
                    pair=Path(tempfile.mkdtemp(dir=root))
                    link=OfficialDesktopLink(pair,"b"*64,object(),fixture=fixture)
                    host=native.CompanionHost(Assistant(pair/"profile.sqlite3"),dsh=link,dsh_text_only=True,
                                              canonical_workbench=enabled,appearance_data_root=data)
                    with patch.object(native,"read_official_appearance",wraps=read_official_appearance) as read:
                        self.assertNotIn("officialAppearance",host.snapshot())
                        self.assertEqual(read.call_count,0)
                    host.begin_shutdown()
            pair=Path(tempfile.mkdtemp(dir=root))
            link=OfficialDesktopLink(pair,"c"*64,object())
            host=native.CompanionHost(Assistant(pair/"profile.sqlite3"),dsh=link,dsh_text_only=True,
                                      canonical_workbench=True,appearance_data_root=data)
            def read_and_close(path):
                self.assertEqual(path,data)
                observed=read_official_appearance(path)
                self.assertEqual(observed,VALUE)
                host.begin_shutdown()
                return observed
            with patch.object(native,"read_official_appearance",side_effect=read_and_close) as read, \
                 patch.object(native,"_canonical_workbench_available",return_value=True):
                state=host.snapshot()
                self.assertNotIn("officialAppearance",state)
                self.assertFalse(state["officialWorkbench"]["available"])
                self.assertNotIn("officialAppearance",host.snapshot())
                self.assertEqual(read.call_count,1)


    def test_one_host_keeps_cosmetic_and_focus_independent_of_single_text_admission(self):
        # Same actual link/Host instance; only the simulated model answer and
        # canonical launcher are replaced. The real one-shot reserve remains.
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);data=root/"data";data.mkdir(mode=0o700)
            pair=root/"pair";pair.mkdir(mode=0o700)
            link=OfficialDesktopLink(pair,"d"*64,object())
            host=native.CompanionHost(Assistant(root/"profile.sqlite3"),dsh=link,dsh_text_only=True,
                                      canonical_workbench=True,appearance_data_root=data,plain_keyboard=True)
            self.assertTrue(self.publish(data,VALUE))
            goals=[]
            def synthetic_answer(owner,request_id,text,admit,*,task_id,revision,current,on_progress):
                self.assertTrue(current() and admit());self.assertEqual(revision,1)
                goals.append(text)
                for phase in ("handoff","sdk_received","model_step","text_formed"):on_progress(phase)
                return "合成的同一官方结果"
            try:
                with patch.object(native,"_canonical_workbench_available",return_value=True), \
                     patch.object(native,"_open_canonical_workbench",return_value=True) as launcher, \
                     patch.object(link,"ask",side_effect=synthetic_answer):
                    initial=host.snapshot()
                    self.assertEqual(initial["officialAppearance"],VALUE)
                    self.assertEqual(initial["officialWorkbench"],{"available":True})
                    self.assertEqual(initial["officialTextPreview"],{"available":True})
                    self.assertTrue(host.command({"kind":"official_workbench_focus"}))
                    self.assertTrue(link.can_accept());self.assertEqual(goals,[])
                    goal="一条完全虚构的自然语言"
                    self.assertTrue(host.command({"kind":"text","text":goal}))
                    for _ in range(200):
                        if host.phase in ("done","error"):break
                        time.sleep(.01)
                    after=host.snapshot()
                    self.assertEqual(after["phase"],"done");self.assertEqual(goals,[goal])
                    self.assertEqual(after["officialTextPreview"],{"available":False})
                    self.assertEqual(after["officialAppearance"],VALUE)
                    self.assertEqual(after["officialWorkbench"],{"available":True})
                    self.assertFalse(host.command({"kind":"text","text":"禁止第二条"}))
                    self.assertTrue(host.command({"kind":"official_workbench_focus"}))
                    self.assertEqual(launcher.call_count,2)
                    self.assertEqual(goals,[goal]);self.assertEqual(link.model_posts,0)
                    self.assertEqual(host.snapshot()["dshTextTurn"],after["dshTextTurn"])
            finally:host.begin_shutdown()
