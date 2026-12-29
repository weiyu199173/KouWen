"""Software checks for GUI's trusted production handoff, not fake API/device proof."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from desktop.qa.native_startup_guide import (Installed,display_choices,valid_key,metrics_record,preview_html,KEY_ENV,PALETTES)

class GuideTests(unittest.TestCase):
    def row(self):
        return {"id":1,"label":"eDP-1","width_pt":1440,"height_pt":900,"scale":1.0,
                "target_signature":"f"*64}
    def test_display_metadata_strict(self):
        actual=display_choices(json.dumps([self.row()]))
        self.assertEqual((actual[0].id,actual[0].width,actual[0].signature),(1,1440,"f"*64))
        for rows in ([],[self.row(),self.row()],[dict(self.row(),target_signature="bad")],
                     [dict(self.row(),id=True)],[dict(self.row(),scale=0)],
                     [dict(self.row(),label="bad\n")]):
            with self.subTest(rows=rows),self.assertRaises(ValueError):
                display_choices(json.dumps(rows))
    def test_handoff_keeps_existing_gates_and_secret_only_in_child_env(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);native=root/"native";(native/"venv/bin").mkdir(parents=True)
            (native/"venv/bin/python").write_bytes(b"fake python bytes")
            (native/"native-x11-verified.sha256").write_text("a"*64)
            i=Installed(root,native,root/"trusted.AppImage")
            d=display_choices(json.dumps([self.row()]))[0]
            with self.assertRaises(ValueError):i.command(d,consent=False,timings=True)
            key="sk-fixture-not-real"
            with patch.dict(os.environ,{KEY_ENV:"old-key","DEEPSEEK_API_KEY":"other-key","DSH_KEY":"other-key"}):
                env=i.child_env(key);unkeyed=i.child_env()
            self.assertEqual(env[KEY_ENV],key)
            self.assertNotIn(KEY_ENV,unkeyed)
            self.assertNotIn("DEEPSEEK_API_KEY",env)
            self.assertNotIn("DSH_KEY",env)
            cmd=i.command(d,consent=True,timings=True)
            for flag in ("--native-view-only","--native-disable-d","--local-aggregate-timings","--native-x11-preview",
                         "--existing-official-app-normally-exited","--confirmed-native-continuous-preview"):
                self.assertIn(flag,cmd)
            self.assertIn(d.signature,cmd)
            self.assertNotIn(key," ".join(cmd))
            self.assertNotIn("--submit-once",cmd)
    def test_invalid_api_key_is_refused(self):
        for key in ("","x","sk-test\nsecret","sk-test secret",None,"超长密钥测试"):
            self.assertFalse(valid_key(key))
        self.assertTrue(valid_key("sk-test-placeholder"))
    def test_preview_canonical_four_palettes_no_key_or_network(self):
        h=preview_html()
        for key,name in PALETTES:self.assertIn(name,h);self.assertIn(key,h)
        self.assertIn("function render(w,h,p,out=",h)
        self.assertIn("default-src 'none'",h)
        self.assertNotIn(KEY_ENV,h)
        self.assertNotIn("http://",h)
        self.assertNotIn("https://",h)
    def test_metrics_never_persist_arbitrary_text(self):
        self.assertIsNone(metrics_record("some plaintext status sk-secret"))
        self.assertIsNone(metrics_record('{"secret":"secret"}'))
        row=metrics_record(json.dumps({"kouwenLocalTiming":1,"first":{"counts":{"admitted":1},
            "unsafe":"private literal","clock":"host.monotonic"},"key":"secret"}))
        self.assertEqual(row["first"]["counts"]["admitted"],1)
        self.assertIsNone(row["first"]["unsafe"]);self.assertNotIn("key",row)
        self.assertEqual(row["first"]["clock"],"host.monotonic")

if __name__=="__main__":unittest.main()
