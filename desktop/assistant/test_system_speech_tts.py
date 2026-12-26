"""Actual AF_UNIX local protocol and fictional SSIP server, never a speaker."""
import socket,threading,unittest
from types import SimpleNamespace
from .system_speech_tts import SystemSpeechDispatcher,SystemSpeechPreferences

class SystemSpeechTest(unittest.TestCase):
    def setUp(self):
        self.events=[];self.frames=[];self.spoken=[];self.diag=[];self.progress=[];self.stop=threading.Event();self.released=[];self.token=object();self.current=True
        def begin():self.events.append('guard');return self.token
        def end(token,known):self.assertIs(token,self.token);self.released.append(known);return known
        self.guard=SimpleNamespace(begin_self_output=begin,self_output_current=lambda t:t is self.token,end_self_output=end)
        self.prefs=SystemSpeechPreferences(1,'system','tide','female1',20);self.scenario='success';self.errors=[];self.threads=[]
        self.tts=SystemSpeechDispatcher(endpoint=lambda:object(),connect=self.connect)
        self.addCleanup(self.tts.close)
    def connect(self,path):
        a,b=socket.socketpair();a.settimeout(.07);b.settimeout(3)
        def server():
            try:self.serve(b)
            except Exception as exc:self.errors.append(type(exc).__name__)
            finally:b.close()
        t=threading.Thread(target=server,daemon=True);self.threads.append(t);t.start();return a
    def serve(self,b):
        r=b.makefile('rb',buffering=0)
        def send(msg):b.sendall(msg.encode())
        try:
            while True:
                raw=r.readline()
                if not raw:return
                cmd=raw.decode().strip();self.frames.append(cmd)
                if cmd=='HISTORY GET CLIENT_ID':send('200-0\r\n200 OK\r\n')
                elif cmd=='LIST OUTPUT_MODULES':send('250-remote-cloud\r\n'+('' if self.scenario=='missing_engine' else '250-espeak-ng\r\n')+'250 OK\r\n')
                elif cmd=='GET OUTPUT_MODULE':send('200-espeak-ng\r\n200 OK\r\n')
                elif cmd=='LIST SYNTHESIS_VOICES':send('250-Mandarin\tcmn\t\r\n250-English\ten-us\t\r\n250 OK\r\n')
                elif cmd=='SPEAK':
                    self.assertEqual(self.events,['guard']);send('230 OK\r\n')
                    data=[]
                    while True:
                        row=r.readline()
                        if row==b'.\r\n':break
                        if not row:raise AssertionError('speech not sealed')
                        data.append(row)
                    self.spoken.append(data)
                    if self.scenario=='delayed_ack':continue
                    send('225-0\r\n225 OK\r\n701-0\r\n701-0\r\n701 BEGIN\r\n')
                    if self.scenario=='success':send('702-0\r\n702-0\r\n702 END\r\n')
                    elif self.scenario=='foreign_terminal':send('702-0\r\n702-5\r\n702 END\r\n');return
                elif cmd=='CANCEL SELF':
                    if self.scenario=='delayed_ack':send('225-0\r\n225 OK\r\n')
                    send('208 OK\r\n703-0\r\n703-0\r\n703 CANCELED\r\n')
                elif cmd.startswith('SET SELF '):send('200 OK\r\n')
                else:raise AssertionError('untrusted command')
        finally:r.close()
    def run_tts(self,text='虚构追问。\n.下一行',request='a'*24):
        def progress(s):
            self.progress.append(s)
            if self.scenario=='stop':self.stop.set()
        outcome=self.tts.run(request,text,lambda:self.current,self.stop,self.guard,preferences=self.prefs,progress=progress,diagnostic=self.diag.append)
        for t in self.threads:t.join(2)
        self.assertEqual(self.errors,[])
        return outcome['status']
    def test_actual_fast_same_client_terminal_and_plain_dotted_text(self):
        self.assertEqual(self.run_tts(),'stream_ended')
        self.assertEqual(self.progress,['system_started']);self.assertEqual(self.released,[True]);self.assertIn('speaker_drained',self.diag)
        self.assertIn('SET SELF OUTPUT_MODULE espeak-ng',self.frames);self.assertIn('SET SELF LANGUAGE cmn',self.frames)
        self.assertIn('SET SELF VOICE_TYPE female1',self.frames);self.assertIn('SET SELF RATE 20',self.frames)
        self.assertEqual(self.spoken[0][-1],b'..\xe4\xb8\x8b\xe4\xb8\x80\xe8\xa1\x8c\r\n')
        self.assertEqual(self.run_tts(),'not_admitted');self.assertEqual(len(self.spoken),1)
    def test_stop_own_message_releases_only_actual_terminal(self):
        self.scenario='stop';self.assertEqual(self.run_tts(),'withdrawn')
        self.assertEqual(self.frames.count('CANCEL SELF'),1);self.assertNotIn('CANCEL ALL',self.frames)
        self.assertEqual(self.released,[True]);self.assertEqual(self.progress,['system_started'])
    def test_foreign_terminal_or_lost_peer_cannot_restore_mic(self):
        self.scenario='foreign_terminal';self.assertEqual(self.run_tts(),'unknown')
        self.assertEqual(self.released,[False]);self.assertIn('output_release_unknown',self.diag)
    def test_late_original_ack_can_prove_own_cancel_not_playback(self):
        self.scenario='delayed_ack';self.assertEqual(self.run_tts(),'unknown')
        self.assertEqual(self.frames.count('CANCEL SELF'),1);self.assertEqual(self.released,[True]);self.assertFalse(self.progress)
    def test_missing_off_or_cloud_never_open_mic_gate_or_fallback(self):
        self.scenario='missing_engine';self.assertEqual(self.run_tts(),'not_admitted');self.assertFalse(self.events or self.spoken)
        before=len(self.frames)
        for mode in ('off','cloud'):
            self.prefs=SystemSpeechPreferences(2,mode,'tide','default',0)
            self.assertEqual(self.run_tts(request='b'*24),'not_admitted')
        self.assertEqual(len(self.frames),before);self.assertFalse(self.released)
