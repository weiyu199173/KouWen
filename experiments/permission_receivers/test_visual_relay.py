"""Real locked SDK -> disposable relay -> fake 127 receivers. No real credentials, capture, devices or provider."""
import base64
from contextlib import contextmanager
from dataclasses import replace
from email.parser import BytesParser
from email import policy
from hashlib import sha256
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import io,json,os,subprocess,threading,time,unittest
from PIL import Image
from .visual_relay import BOTH,FILES,MESSAGES,SYSTEM,Destination,VisualRelay

PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
# Frozen fingerprint of this synthetic sample, characterized independently in official_routes.mjs.
WIRE='e68bb6828d842a6c845223b2966aef7c28134491c003f940020e17ee8b06391d'
GOAL='用户目标\nFICTIONAL-PERMISSION-TEST'
SCOPE=('fixture-owner','fixture-project','fixture-task',2,'capture-4')


@contextmanager
def receiver(mode):
    class H(BaseHTTPRequestHandler):
        def log_message(self,*_):pass
        def do_POST(self):
            srv=self.server
            raw=self.rfile.read(int(self.headers['Content-Length']))
            hdrs=dict(self.headers)
            ctype=self.headers['Content-Type']
            srv.trace.append((self.path,raw,hdrs))
            if self.path==FILES:
                if srv.confirm:srv.confirm()
                if mode=='404':self.send_error(404);return
                if mode=='redirect':self.send_response(307);self.send_header('Location',srv.other);self.end_headers();return
                body=json.dumps({'type':'file','id':'file_fixture','mime_type':'image/webp','created_at':'2026-01-01T00:00:00Z','size_bytes':44,'filename':'fixture.webp'}).encode()
                self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(body);return
            if self.path!=MESSAGES:self.send_error(404);return
            events=[{'type':'message_start','message':{'id':'fixture','model':'deepseek-flash','usage':{'input_tokens':1,'output_tokens':0}}},
                {'type':'content_block_start','index':0,'content_block':{'type':'text','text':''}},
                {'type':'content_block_delta','index':0,'delta':{'type':'text_delta','text':'synthetic'}},{'type':'content_block_stop','index':0},
                {'type':'message_delta','delta':{'stop_reason':'end_turn'},'usage':{'output_tokens':1}},{'type':'message_stop'}]
            self.send_response(200);self.send_header('Content-Type','text/event-stream');self.end_headers()
            self.wfile.write(''.join('event: '+v['type']+'\ndata: '+json.dumps(v)+'\n\n' for v in events).encode())
    with ThreadingHTTPServer(('127.0.0.1',0),H) as srv:
        srv.trace=[];srv.confirm=None;th=threading.Thread(target=srv.serve_forever,kwargs={'poll_interval':.02},daemon=True);th.start()
        try:yield srv
        finally:srv.shutdown();th.join(1)


class Check(unittest.TestCase):
    def setUp(self):
        self.ok=True;self.scope=SCOPE
        self.b=self.enterContext(receiver('other'))
        self.addCleanup(lambda:self.assertEqual(self.b.trace,[]))
    def start(self,mode='upload'):
        self.a=self.enterContext(receiver(mode));self.a.other=f'http://127.0.0.1:{self.b.server_port}/v1/files'
        self.dest=Destination(self.a.server_port,BOTH,WIRE,sha256(PNG).hexdigest(),GOAL,time.monotonic()+30,SCOPE)
        self.check=lambda stage,e: self.ok and e.receiver_port==self.dest.port and e.scope==self.scope and e.path in BOTH and e.source_sha256==sha256(PNG).hexdigest()
    def client(self,relay,**kwargs):
        cmd=['node','experiments/permission_receivers/relay_client.mjs']
        args={'port':relay.port,'secret':relay.secret,'goal':GOAL,**kwargs}
        x=subprocess.run(cmd,input=json.dumps(args),text=True,capture_output=True,timeout=20,env={'PATH':os.environ['PATH']})
        self.assertEqual(x.returncode,0,'isolated SDK client failed');return x.stdout.strip()
    def open(self,dest=None):
        return self.enterContext(VisualRelay(dest or self.dest,'offline-fixture-upstream',self.check))
    def test_actual_upload_then_file_reference(self):self.good(False)
    def test_actual_404_then_same_approved_inline_pixels(self):self.good(True)
    def good(self,inline):
        self.start('404' if inline else 'upload')
        relay=self.open()
        lengths=[]
        original=relay.handle
        def measured(h):
            lengths.append((h.path,int(h.headers['Content-Length']),sum(len(k)+len(v)+4 for k,v in h.headers.items())+2))
            return original(h)
        relay.handle=measured
        self.assertEqual(self.client(relay),'suggestion')
        if os.environ.get('KW_FIXTURE_COUNTS')=='1':
            # UTF-8 byte lengths for ASCII fixture header lines incl CRLF; not connection-level costs.
            outbound=[(path,len(b),sum(len(k)+len(v)+4 for k,v in hs.items())+2) for path,b,hs in self.a.trace]
            print('inline' if inline else 'ref','SDK->relay (path,body,header):',lengths,'relay->fixture:',outbound)
        self.assertEqual([c[0] for c in self.a.trace],[FILES,MESSAGES])
        (_,raw,h),(_,body,hm)=self.a.trace
        for hdr in (h,hm):
            lower={k.lower():v for k,v in hdr.items()}
            self.assertEqual(lower['x-api-key'],'offline-fixture-upstream')
            self.assertNotIn(relay.secret,lower.values())
            self.assertFalse({'x-deepseek-harness-user-id','x-deepseek-harness-session-id'} & lower.keys())
        itemlist=BytesParser(policy=policy.default).parsebytes(('Content-Type: '+h['Content-Type']+'\r\n\r\n').encode()+raw)
        img,=[p.get_payload(decode=True) for p in itemlist.iter_parts() if p.get_param('name',header='content-disposition')=='file']
        self.assertEqual(sha256(img).hexdigest(),WIRE)
        result=json.loads(body);self.assertEqual(result['system'],SYSTEM)
        self.assertEqual(set(result),{'model','system','stream','max_tokens','messages'})
        goal,visual=result['messages'][0]['content'];self.assertEqual(goal,{'type':'text','text':GOAL})
        self.assertNotIn(b'/attachments/',body)
        src=visual['source']
        if inline:self.assertEqual(base64.b64decode(src['data']),img)
        else:self.assertEqual(src,{'type':'file','file_id':'file_fixture'})
        self.assertEqual(self.client(relay),'no-suggestion')
        self.assertEqual(len(self.a.trace),2)
    def test_wrong_encoded_frame_before_any_receiver(self):
        self.start();r=self.open();out=io.BytesIO();Image.new('RGB',(8,5),'blue').save(out,'PNG')
        self.assertEqual(self.client(r,wrongImage=base64.b64encode(out.getvalue()).decode()),'no-suggestion')
        self.assertEqual(self.a.trace,[])
    def test_partial_scope_expiry_or_missing_prevents_start(self):
        self.start()
        for routes,end in (({FILES},30),({MESSAGES},30),(BOTH,-1),(frozenset(),30)):
            with self.subTest(routes=routes,end=end),self.assertRaises(ValueError):
                self.open(replace(self.dest,paths=frozenset(routes),deadline=time.monotonic()+end))
        self.assertEqual(self.a.trace,[])
    def test_wrong_recipient_claim_and_revocation(self):
        self.start()
        # Bind grant to two independently constructed destinations (not just a shared account/model name).
        expected=(self.dest.port,self.dest.scope)
        def view(dest):
            return lambda stage,e:self.ok and (dest.port,e.scope)==expected
        other=replace(self.dest,port=self.b.server_port)
        with self.assertRaises(ValueError):
            with VisualRelay(other,'offline-fixture-upstream',view(other)):self.fail('opened wrong receiver')
        self.ok=False
        with self.assertRaises(ValueError):
            with VisualRelay(self.dest,'offline-fixture-upstream',view(self.dest)):self.fail('opened cancelled turn')
        self.assertEqual(self.a.trace,[])
    def test_cancel_after_upload_does_not_recall_or_send_followup(self):
        self.start();r=self.open();self.a.confirm=lambda:setattr(self,'ok',False)
        self.assertEqual(self.client(r),'no-suggestion');self.assertEqual([c[0] for c in self.a.trace],[FILES])
    def test_currentness_rechecked_after_reserve_and_before_body_write(self):
        self.start();original=self.check
        self.check=lambda phase,e:original(phase,e) and phase!='write'
        self.assertEqual(self.client(self.open()),'no-suggestion');self.assertEqual(self.a.trace,[])
    def test_stale_goal_in_actual_message_is_never_forwarded(self):
        self.start();r=self.open()
        self.assertEqual(self.client(r,goal='fictional different goal'),'no-suggestion')
        # Files cannot attest a FUTURE Messages body; a correctly authorized upload already occurred.
        self.assertEqual([c[0] for c in self.a.trace],[FILES])
    def test_redirect_is_not_external_authority_or_inline_regrant(self):
        self.start('redirect');r=self.open()
        self.assertEqual(self.client(r),'no-suggestion');self.assertEqual([c[0] for c in self.a.trace],[FILES])
    def test_never_forwards_model_listing_private_secret_or_other_paths(self):
        self.start();r=self.open()
        for method,path,key in [('GET','/models',r.secret),('POST','/different',r.secret),('POST',FILES,'wrong-local-secret')]:
            c=HTTPConnection('127.0.0.1',r.port,timeout=2)
            try:c.request(method,path,b'{}',{'x-api-key':key});self.assertEqual(c.getresponse().status,403)
            finally:c.close()
        self.assertEqual(self.a.trace,[])

if __name__=='__main__':unittest.main(verbosity=2)
