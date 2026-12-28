import hashlib, json, os, pathlib, subprocess, sys, tempfile, unittest, zipfile
from unittest.mock import patch
from computer_engine.ci.offline_wheel_lock import verify, read_pins

def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
class TestWheelLock(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=pathlib.Path(self.tmp.name);self.w=self.root/'wheelhouse';self.w.mkdir();self.lock=self.root/'requirements.lock'
        self.a=self.w/'sample_pkg-1.0.0-py3-none-any.whl'
        with zipfile.ZipFile(self.a,'w') as z:
            z.writestr('sample_pkg-1.0.0.dist-info/METADATA','Name: sample-pkg\nVersion: 1.0.0\nMetadata-Version: 2.1\n')
            z.writestr('sample_pkg-1.0.0.dist-info/WHEEL','Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
            z.writestr('sample_pkg-1.0.0.dist-info/RECORD','')
        self.h=digest(self.a);self.lock.write_text('sample-pkg==1.0.0 \\\n --hash=sha256:'+self.h+'\n')
    def tearDown(self):self.tmp.cleanup()
    def test_exact_hash_and_no_network_install_recipe(self):
        with patch('subprocess.Popen',side_effect=AssertionError('must not invoke subprocess')):
            r=verify(self.lock,self.w)
        self.assertEqual(r['wheel_count'],1);self.assertEqual(r['files'][0]['sha256'],self.h);self.assertEqual(r['missing_compatible_here'],[])
        self.assertIn('--require-hashes',r['offline_install_argv']);self.assertIn('--no-index',r['offline_install_argv']);self.assertIn('--only-binary=:all:',r['offline_install_argv'])
    def test_actual_module_cli_success_and_rejects_bad_lock(self):
        cmd=[sys.executable,'-B','-m','computer_engine.ci.offline_wheel_lock',str(self.lock),str(self.w)]
        result=subprocess.run(cmd,capture_output=True,text=True,check=True)
        self.assertEqual(json.loads(result.stdout)['wheel_count'],1)
        self.lock.write_text('sample-pkg==1.0.0\n')
        result=subprocess.run(cmd,capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0);self.assertIn('SHA256',result.stderr)
    def test_tampered_bytes(self):
        self.a.write_bytes(b'tampered');self.assertRaises(ValueError,verify,self.lock,self.w)
    def test_name_and_version_binding(self):
        self.a.rename(self.w/'sample_pkg-2.0.0-py3-none-any.whl');self.assertRaises(ValueError,verify,self.lock,self.w)
    def test_missing_active_and_inventory_only(self):
        self.lock.write_text(self.lock.read_text()+'missing==1 --hash=sha256:'+'f'*64+'\n');self.assertRaises(ValueError,verify,self.lock,self.w)
        r=verify(self.lock,self.w,inventory_only=True);self.assertEqual(r['missing_compatible_here'],['missing']);self.assertNotIn('offline_install_argv',r)
    def test_marker_and_incompatible_wheel(self):
        self.lock.write_text(self.lock.read_text()+"win-only==1 ; python_version < '1.0' --hash=sha256:"+'f'*64+'\n');self.assertEqual(verify(self.lock,self.w)['active_requirements'],1)
        self.a.rename(self.w/'sample_pkg-1.0.0-cp27-cp27m-win_amd64.whl');self.assertRaises(ValueError,verify,self.lock,self.w)
    def test_lock_refuses_direct_url_unpinned_options_and_missing_hash(self):
        for line in ['sample @ https://example.invalid/file.whl','sample>=1','sample==1.*','-r other.txt','--find-links https://example.invalid','sample==1 --hash=sha256:'+self.h+' --index-url=https://example.invalid']:
            self.lock.write_text(line+'\n');self.assertRaises(ValueError,read_pins,self.lock)
        self.lock.write_text('sample==1\n');self.assertRaises(ValueError,read_pins,self.lock)
    def test_refuse_external_symlink_and_nonwheel(self):
        other=self.w/'other-1-py3-none-any.whl';other.symlink_to(self.a);self.assertRaises(ValueError,verify,self.lock,self.w);other.unlink()
        (self.w/'metadata.txt').write_text('not a wheel');self.assertRaises(ValueError,verify,self.lock,self.w)
    def test_duplicate_active_pin(self):
        self.lock.write_text(self.lock.read_text()*2);self.assertRaises(ValueError,read_pins,self.lock)
if __name__=='__main__':unittest.main()
