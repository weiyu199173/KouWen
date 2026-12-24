"""Pure/owned local tests for the QA's private admission. Never starts DSH."""
import json
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase
from desktop.qa.native_dsh_official_desktop_host_probe import _ready, _SocketOutput, _owned_peer, _artifact
from desktop.qa.native_dsh_official_web_probe import _stop_owned

NONCE="1"*64
ORIGIN="http://127.0.0.1:34567"
def wire(**changes):
    data=dict(kind="ready",nonce=NONCE,origin=ORIGIN,protocol="official-desktop-alpha1")
    data.update(changes);return json.dumps(data).encode()+b"\n"

class DesktopPrivateTransportTest(TestCase):
    def test_exact_private_ready(self):
        self.assertEqual(_ready(wire(),NONCE),ORIGIN)
        for changes in (dict(nonce="2"*64),dict(origin="http://localhost:34567"),
                        dict(origin="http://127.0.0.1:0"),dict(origin="http://127.0.0.1:65536"),
                        dict(origin=ORIGIN+"/"),dict(protocol="other"),dict(extra=True)):
            self.assertIsNone(_ready(wire(**changes),NONCE))
        self.assertIsNone(_ready(wire()[:-1],NONCE))
        self.assertIsNone(_ready(wire()[:-2]+b',"kind":"ready"}\n',NONCE))

    def test_exact_writer_close_signals_peer_eof_even_while_socket_owned(self):
        a,b=socket.socketpair()
        with a,b:
            output=_SocketOutput(a);output.write(b"one\n");output.flush()
            self.assertEqual(b.recv(16),b"one\n");output.close()
            b.settimeout(.2);self.assertEqual(b.recv(16),b"")


    def test_real_owned_unix_child_peer_and_foreign_peer(self):
        a,b=socket.socketpair()
        with tempfile.TemporaryDirectory(prefix="kw-desk-test-") as root,a,b,socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as listener:
            path=str(Path(root)/"socket");listener.bind(path);listener.listen(1);listener.settimeout(3)
            child="import socket,sys,time; s=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM); s.connect(sys.argv[1]); time.sleep(30)"
            parent="import subprocess,sys; p=subprocess.Popen([sys.executable,'-c',sys.argv[1],sys.argv[2]]); p.wait()"
            process=subprocess.Popen([sys.executable,"-c",parent,child,path],
                    stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
            try:
                peer,_=listener.accept()
                with peer:
                    self.assertTrue(_owned_peer(peer,process))
                    self.assertFalse(_owned_peer(a,process))
            finally:self.assertTrue(_stop_owned(process))

    def test_not_an_installer_or_arbitrary_app_image(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"not-official"
            p.write_bytes(b"fake");p.chmod(0o700)
            self.assertIsNone(_artifact(p))
            self.assertIsNone(_artifact(Path("not-official")))
