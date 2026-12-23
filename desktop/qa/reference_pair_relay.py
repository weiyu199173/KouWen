"""2.4 fixture-only dual-image evidence/loopback receiver. Never a product grant.

Both expected pictures come from an independently witnessed local source, not
the incoming SDK bytes. The existing one-picture production relay is unchanged.
No real recipient/key, no OS capture/mic/input, no callable product entry point.
"""
import base64
from hashlib import sha256
from hmac import compare_digest
import io
import re
import time

from PIL import Image
from desktop.control.loop import Frame
from desktop.dsh_visual.reference_evidence import Bounds, ReferenceWindow
from desktop.dsh_visual.scope_relay import (BOTH, FILES, MESSAGES, Destination, VisualRelay,
                                            LIMIT, REPLY_LIMIT, SYSTEM, decode, dump, need)

LEGEND = '第一张是讲话时的历史画面，仅用于理解指代；第二张是当前画面。两图都不是授权或执行结果。'
ROLE = ('speaking','current')


class RecordedSource:
    """Fixture-local bind at original capture time, never an upload-derived digest.
    Holds only two approved producer Frame objects. No capture/permission API.
    """
    def __init__(self, refs):
        need(type(refs) is ReferenceWindow)
        self.refs,self.frames,self.retired=refs,{},False

    def record(self, frame, span):
        need(not self.retired and len(self.frames)<2 and type(frame) is Frame
             and type(span) is Bounds and type(frame.captured) is float
             and span.lo <= int(frame.captured*1_000_000_000) <= span.hi)
        surface=self.refs.origin.surface
        need(frame.focus==surface.focus and frame.target_scope==surface.witness()
             and frame.clock_domain=='host-monotonic')
        need(self.refs.frame(self.refs.origin,span,(frame.width,frame.height)))
        with self.refs.lock:
            if not self.refs.frames or self.refs.frames[-1][0] is not span:
                self.retired=True
                raise ValueError('capture ordinal changed')
            ordinal=self.refs.frames[-1][1]
            self.frames[ordinal]=frame
        return ordinal

    def close(self):
        self.retired=True
        self.frames.clear()


class ApprovedPair:
    """Private synthetic-source authority; cannot be reconstructed from HTTP.
    Host fixture must supply the already witnessed Frames and a separate explicit
    dual-grant predicate. This binder is not wired into production ScopeAccess.
    """
    def __init__(self, source, capture, utterance, goal, port, dual_live):
        need(type(source) is RecordedSource and not source.retired and callable(dual_live) and dual_live() is True)
        refs=source.refs
        self.source=source
        need(type(goal) is str and goal and len(goal) <= 1800)
        self.refs,self.origin,self.capture,self.utterance=refs,refs.origin,capture,utterance
        self.dual_live=dual_live
        assoc=refs.view(self.origin,capture,utterance)
        need(assoc.status=='associated' and len(assoc.candidates)==1 and assoc.current is not None)
        self.ordinals=(assoc.candidates[0],assoc.current)
        need(set(source.frames)==set(self.ordinals) and self.ordinals[0]<self.ordinals[1])
        prompt=LEGEND+'\n用户目标\n'+goal
        self.prompt=prompt
        # Capture metadata is copied under the existing source's lock. Never
        # call the Host from inside that lock. Each Frame must be independently
        # bound to the exact approved ordinal/timestamp/geometry.
        with refs.lock:
            spans={ordinal:span for span,ordinal in refs.frames}
        self.expected=[]
        for role,ordinal in zip(ROLE,self.ordinals):
            frame=source.frames[ordinal]
            need(type(frame) is Frame and frame.focus==self.origin.surface.focus and
                 frame.target_scope==self.origin.surface.witness() and
                 frame.clock_domain=='host-monotonic' and type(frame.captured) is float and
                 type(frame.png) is bytes and 0<len(frame.png)<=2*1024*1024 and
                 type(frame.width) is int and type(frame.height) is int and
                 0<frame.width*frame.height<=1280*960)
            span=spans[ordinal]
            need(span.lo <= int(frame.captured*1_000_000_000) <= span.hi)
            with Image.open(io.BytesIO(frame.png),formats=('PNG',)) as im:
                need(im.size==(frame.width,frame.height) and im.size==refs.geometry and
                     getattr(im,'n_frames',1)==1 and im.getexif().get(274,1)==1)
                pixels=im.convert('RGBA').tobytes()
            dest=Destination(port,BOTH,(frame.width,frame.height),sha256(pixels).hexdigest(),
                             sha256(frame.png).hexdigest(),prompt,frame.captured+25.,
                             (self.origin.task_id,self.origin.revision,role,ordinal))
            dest.check()
            self.expected.append(dest)
        self.expected=tuple(self.expected)
        # Equal decoded pictures would require a distinct explicit dedup/role
        # contract. Do not infer roles from upload order or file claims.
        need(self.expected[0].rgba_sha256!=self.expected[1].rgba_sha256)
        self.check()

    def check(self):
        need(not self.source.retired and self.dual_live() is True)
        assoc=self.refs.view(self.origin,self.capture,self.utterance)
        need(assoc.status=='associated' and assoc.candidates==(self.ordinals[0],)
             and assoc.current==self.ordinals[1])
        for dest in self.expected:
            dest.check()
        need(self.dual_live() is True)


class PairRelay(VisualRelay):
    """Test-only transport. Reuses the production strict single-frame pixel
    decoder and normalization per role, but no one-picture token can admit a pair.
    """
    def __init__(self, approval):
        need(type(approval) is ApprovedPair)
        approval.check()
        self.approval=approval
        super().__init__(approval.expected[0],'offline-fixture-upstream',lambda *_:False)
        self.slots=tuple(VisualRelay(dest,'offline-fixture-upstream',lambda *_:False)
                         for dest in approval.expected)
        self.spent=set()
        self.message_spent=False
        self.failed=False

    def check(self, *_):
        need(not self.closed.is_set() and not self.failed)
        self.approval.check()

    def _file(self,ctype,data):
        matches=[]
        for i,slot in enumerate(self.slots):
            try:
                normalized=slot.file_body(ctype,data)
            except (ValueError,TypeError,KeyError,OSError,AttributeError,IndexError,OverflowError):
                continue
            matches.append((i,slot,normalized))
        need(len(matches)==1)
        i,slot,(ct,body)=matches[0]
        need(i not in self.spent and not self.message_spent)
        self.spent.add(i)  # once write permitted, never reissue ambiguous delivery
        return slot,ct,body

    def _message(self,data):
        need(not self.message_spent and self.spent=={0,1})
        obj=decode(data)
        need(type(obj) is dict and set(obj)<={'model','stream','messages','max_tokens','thinking',
                    'output_config','system','tools'} and obj.get('model')=='deepseek-flash' and
                    obj.get('stream') is True and obj.get('tools',[])==[])
        msgs=obj['messages']
        need(type(msgs) is list and len(msgs)==1 and set(msgs[0])=={'role','content'}
             and msgs[0]['role']=='user')
        blocks=msgs[0]['content']
        need(type(blocks) is list and 3<=len(blocks)<=5 and
             blocks[0]=={'type':'text','text':self.approval.prompt})
        output=[blocks[0]]
        n=1
        for slot in self.slots:
            # Allow only the exact SDK normalization label for the *next*
            # independently witnessed image, never arbitrary text between roles.
            if n<len(blocks) and blocks[n].get('type')=='text':
                text=blocks[n]
                need(set(text)=={'type','text'} and isinstance(text['text'],str) and
                     len(text['text'])<4096 and re.fullmatch(
                         r'Image sha256:'+slot.wire_sha256+r'; request preview [1-9][0-9]{0,4}x[1-9][0-9]{0,4}px\.(?: Normalized copy [^\r\n]+)?',
                         text['text']) is not None)
                n+=1
            need(n<len(blocks))
            block=blocks[n];n+=1
            need(set(block)=={'type','source'} and block['type']=='image')
            src=block['source']
            if slot.upload_state=='reference':
                need(src=={'type':'file','file_id':slot.local_id})
                downstream={'type':'file','file_id':slot.file_id}
            else:
                need(slot.upload_state=='inline' and set(src)=={'type','media_type','data'} and
                     src['type']=='base64' and src['media_type']==slot.mime and
                     compare_digest(sha256(base64.b64decode(src['data'],validate=True)).hexdigest(),slot.wire_sha256))
                downstream={'type':'base64','media_type':'image/png',
                            'data':base64.b64encode(slot.clean_data).decode('ascii')}
            output.append({'type':'image','source':downstream})
        need(n==len(blocks))
        self.message_spent=True
        return dump({'model':'deepseek-flash','stream':True,'max_tokens':1024,'system':SYSTEM,
                     'messages':[{'role':'user','content':output}]})

    def _receipt(self,slot,status,payload):
        if status==404:
            slot.upload_state='inline'
            return b'{}'
        need(status==200)
        obj=decode(payload);fid=obj.get('id')
        need(obj.get('type')=='file' and isinstance(fid,str) and
             re.fullmatch(r'file_[A-Za-z0-9_-]{1,96}',fid) is not None and
             obj.get('mime_type')=='image/png' and type(obj.get('size_bytes')) is int and
             obj['size_bytes']==slot.file_size)
        need(all(other is slot or other.file_id!=fid for other in self.slots))
        stamp=obj.get('created_at')
        need(type(stamp) is str and re.fullmatch(r'[0-9T:.+Z-]{16,40}',stamp) is not None)
        import secrets
        slot.upload_state='reference';slot.file_id=fid
        slot.local_id='file_local_'+secrets.token_hex(16)
        return dump(dict(id=slot.local_id,type='file',created_at=stamp,mime_type=slot.mime,
                         size_bytes=slot.input_size,filename='accepted-frame.'+slot.mime.split('/')[1]))

    def handle(self,h):
        acquired=False;conn=None
        try:
            h.connection.settimeout(2)
            def one(name):
                vals=h.headers.get_all(name,[])
                need(len(vals)==1)
                return vals[0]
            need(h.client_address[0]=='127.0.0.1' and one('Host')==f'127.0.0.1:{self.port}')
            need(h.headers.get('Origin') is None and h.headers.get('Transfer-Encoding') is None)
            need(compare_digest(one('x-api-key'),self.secret))
            path=h.path;need(path in BOTH)
            n=one('Content-Length');need(n.isdecimal() and 0<int(n)<=LIMIT)
            # SDK may send Files concurrently. Serialize only this private pair;
            # recheck after waiting. Do not assign a role by arrival order.
            acquired=self.serial.acquire(timeout=2);need(acquired)
            self.check()
            data=h.rfile.read(int(n));need(len(data)==int(n))
            ctype=one('Content-Type');slot=None
            if path==FILES:
                slot,ctype,body=self._file(ctype,data)
            else:
                need(ctype=='application/json')
                body=self._message(data)
            self.check()
            conn,route,key=self.upstream(path)  # inherited fixed loopback only
            conn.connect()
            self.check()  # last gate before any bytes cross receiver boundary
            hdr={'Content-Type':ctype,'x-api-key':key,'anthropic-version':'2023-06-01'}
            if path==FILES or any(s.upload_state=='reference' for s in self.slots):
                hdr['anthropic-beta']='files-api-2025-04-14'
            if path==MESSAGES:hdr['Accept']='text/event-stream'
            conn.request('POST',route,body,headers=hdr)
            reply=conn.getresponse()
            payload=reply.read(REPLY_LIMIT+1);need(len(payload)<=REPLY_LIMIT)
            status=reply.status
            if slot is not None:
                payload=self._receipt(slot,status,payload);ctype='application/json'
            else:
                need(status==200 and reply.getheader('Content-Type','').split(';')[0]=='text/event-stream')
                ctype='text/event-stream'
            self.check()  # an already received File is still counted if then withdrawn
            h.send_response(status);h.send_header('Content-Type',ctype)
            h.send_header('Content-Length',str(len(payload)));h.end_headers();h.wfile.write(payload)
        except Exception:
            # An ambiguous/failed member retires the whole pair; no repair by sending
            # a second copy, swapping the roles, or falling back to production.
            self.failed=True
            try:h.fail()
            except OSError:pass
        finally:
            if conn:conn.close()
            if acquired:self.serial.release()
