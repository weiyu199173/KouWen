"""Real Node publication and real Python read of synthetic local visual files."""
import json,os,subprocess,tempfile,unittest
from pathlib import Path
from desktop.assistant.official_appearance import read_official_appearance,appearance_value

VALUE=dict(translucency=85,intensity=100,reduce=False,follow=True)
ROOT=Path(__file__).resolve().parents[2]

class OfficialAppearanceTest(unittest.TestCase):
    def publish(self,root,value):
        script="import {publishAppearance} from './packages/dsh-appearance-settings/appearance-file.mjs';console.log(publishAppearance(process.argv[1],JSON.parse(process.argv[2])));"
        return subprocess.run(["node","--input-type=module","-e",script,str(root),json.dumps(value)],
                              cwd=ROOT,check=True,capture_output=True,text=True,timeout=5).stdout.strip()=="true"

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
