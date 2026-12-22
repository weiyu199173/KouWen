"""Only synthetic images; exercise the actual allowlisted body projection."""
import base64
from email.parser import BytesParser
from email import policy
from hashlib import sha256
import io,json,time,unittest
from unittest.mock import Mock
from PIL import Image,PngImagePlugin
from desktop.control.loop import Frame
from desktop.dsh_visual import VisualModel
from desktop.dsh_visual.scope_relay import Destination,VisualRelay,BOTH


class RelayBoundaries(unittest.TestCase):
    def test_hidden_nonpixel_chunk_never_reaches_files_or_inline(self):
        im=Image.new('RGBA',(2,1),(100,99,2,255))
        out=io.BytesIO();extra=PngImagePlugin.PngInfo();extra.add_text('metadata','NOT-FORWARD-THIS')
        im.save(out,'PNG',pnginfo=extra)
        original=out.getvalue();self.assertIn(b'NOT-FORWARD-THIS',original)
        raw=b'--bound\r\nContent-Disposition: form-data; name="expires_after[anchor]"\r\n\r\ncreated_at\r\n--bound\r\nContent-Disposition: form-data; name="expires_after[seconds]"\r\n\r\n604800\r\n--bound\r\nContent-Disposition: form-data; name="file"; filename="other.png"\r\nContent-Type: image/png\r\n\r\n'+original+b'\r\n--bound--\r\n'
        dest=Destination(1,BOTH,im.size,sha256(im.tobytes()).hexdigest(),sha256(original).hexdigest(),'用户目标\nsample',time.monotonic()+10,('test',1))
        relay=VisualRelay(dest,'offline-fixture-upstream',lambda *_:True)
        ct,body=relay.file_body('multipart/form-data; boundary=bound',raw)
        uploaded=next(p for p in BytesParser(policy=policy.default).parsebytes(('Content-Type: '+ct+'\r\n\r\n').encode()+body).iter_parts() if p.get_filename()).get_payload(decode=True)
        self.assertNotIn(b'NOT-FORWARD-THIS',uploaded)
        with Image.open(io.BytesIO(uploaded)) as clean:self.assertEqual(clean.tobytes(),im.tobytes());self.assertFalse(clean.info)
        relay.upload_state='inline'
        msg={'model':'deepseek-flash','stream':True,'messages':[{'role':'user','content':[{'type':'text','text':dest.authorized_text},
          {'type':'image','source':{'type':'base64','media_type':'image/png','data':base64.b64encode(original).decode()}}]}]}
        after=json.loads(relay.message_body(json.dumps(msg).encode()))
        self.assertEqual(base64.b64decode(after['messages'][0]['content'][-1]['source']['data']),uploaded)

    def test_per_http_owner_witness_expires_while_sampling_unchanged_screen(self):
        task=Mock();task.goal=task.original_goal='fixture';task.task_id='a'*32;task.revision=1
        image=Image.new('RGB',(4,4),'white');data=io.BytesIO();image.save(data,'PNG')
        frame=Frame(data.getvalue(),4,4,12,time.monotonic())
        model=VisualModel('offline-fixture',lambda:False,task=task,owner_check=lambda:True)
        gate=Mock();gate.current.return_value=True
        gate.ask_again.side_effect=lambda:time.sleep(.08) or True
        answers=[]
        def exchange(_frame,_prompt,final,*_args,**_kw):
            answers.append(final())
            raise ValueError('end local fixture')
        model._bounded_exchange=exchange
        with self.assertRaises(ValueError):model.decide_observed(task.goal,frame,(),gate)
        self.assertEqual(answers,[False])
