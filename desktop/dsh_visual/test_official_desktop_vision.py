"""Full desktop official recipient seam: actual RootIntent/Task/serializer,
private signed fixture peer and Python→actual Node validator. No real API or
user desktop. AF_UNIX fixture replacement is explicit, not physical evidence.
"""
import hashlib,io,json,os,shutil,subprocess,tempfile,threading,time,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from desktop.assistant import Assistant,delegation
from desktop.assistant.official_desktop_link import _json,_mac
from desktop.assistant.official_ordinary_link import OfficialOrdinaryLink
from desktop.assistant.official_root_model import OfficialRootModelLink
from desktop.assistant.root_intent import RootIntent
from .official_desktop_vision import OfficialDesktopVisionLink,_body,_digest,_decision,_DOMAIN,_KIND
from .freefall_native import NativeUnavailable


def image(color='blue',size=(1920,1080)):
    out=io.BytesIO();Image.new('RGB',size,color).save(out,'PNG');return out.getvalue()


class OfficialDesktopVision(unittest.TestCase):
    def test_actual_python_body_and_node_validator_full_resolution_and_many_ordinals(self):
        if not shutil.which('node'):self.skipTest('Node unavailable')
        png=image();facts=dict(width=1920,height=1080,ordinal=37,after_action=True)
        history=({'state':'readback_verified','command':'press ctrl+tab'},{'state':'submitted','command':'click 123 456'})
        payload=_body('fictional actual task',png,facts,history).decode();secret='a'*64
        fields=dict(kind=_KIND,nonce='b'*64,requestId='c'*24,taskId='d'*32,revision=1,rootRequestId='e'*24,inputHash='f'*64,goalHash=_digest('fictional actual task'),ordinal=12,frameOrdinal=37,bodyHash=_digest(payload))
        fields['mac']=_mac(secret,[_DOMAIN+'-grant-v1',*fields.values()])
        root=Path(__file__).resolve().parents[2];module=(root/'packages/dsh-ordinary/root-desktop-visual-carrier.mjs').as_uri()
        script=f'''import {{verifyDesktopVisualGrant,verifyDesktopVisionBody,checkedDesktopModelDecision}} from {json.dumps(module)};
import fs from 'node:fs';const x=JSON.parse(fs.readFileSync(0,'utf8'));
const g=verifyDesktopVisualGrant(x.grant,x.secret);const w=g&&verifyDesktopVisionBody(x.body,g);
if(!w||w.frameOrdinal!==37||!w.frameHash)process.exit(2);
if(verifyDesktopVisualGrant({{...x.grant,taskId:'1'.repeat(32)}},x.secret))process.exit(3);
if(verifyDesktopVisionBody(x.body+' ',g))process.exit(4);
const result={{choices:[{{finish_reason:'stop',message:{{role:'assistant',content:JSON.stringify({{kind:'action',previous:'verified',command:'drag 11 12 71 81',summary:''}})}}}}]}};
if(!checkedDesktopModelDecision(JSON.stringify(result)))process.exit(5);
process.stdout.write('exact full desktop wire accepted');'''
        r=subprocess.run(['node','--input-type=module','-e',script],input=_json({'grant':fields,'secret':secret,'body':payload}),stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
        self.assertEqual(r.stdout,b'exact full desktop wire accepted')
        with self.assertRaises(NativeUnavailable):_body('fictional',png,dict(facts,width=1280),history)

    def test_no_input_correction_has_only_fixed_receipt_reason_in_signed_body(self):
        png=image(size=(50,40));facts=dict(width=50,height=40,ordinal=3,after_action=False,review_refusal='keyboard_focus_unavailable')
        payload=_body('fictional open visible app',png,facts,()).decode();c=json.loads(json.loads(payload)['messages'][1]['content'][0]['text'])
        self.assertEqual(c['history'],[]);self.assertEqual(c['reviewRefusal'],'keyboard_focus_unavailable')
        with self.assertRaises(NativeUnavailable):_body('fictional',png,dict(facts,review_refusal='arbitrary private text'),())
        if not shutil.which('node'):self.skipTest('Node unavailable')
        module=(Path(__file__).resolve().parents[2]/'packages/dsh-ordinary/root-desktop-visual-carrier.mjs').as_uri()
        script=f"""import {{verifyDesktopVisionBody}} from {json.dumps(module)};
import fs from 'node:fs';import {{createHash}} from 'node:crypto';
const d=JSON.parse(fs.readFileSync(0,'utf8'));
if(!verifyDesktopVisionBody(d.body,d.grant))process.exit(2);
if(verifyDesktopVisionBody(d.body,{{...d.grant,ordinal:1}}))process.exit(3);
const msg=JSON.parse(d.body);const user=JSON.parse(msg.messages[1].content[0].text);user.reviewRefusal='raw';
msg.messages[1].content[0].text=JSON.stringify(user);const bad=JSON.stringify(msg);
if(verifyDesktopVisionBody(bad,{{...d.grant,bodyHash:createHash('sha256').update(bad).digest('hex')}}))process.exit(4);"""
        g=dict(goalHash=_digest('fictional open visible app'),ordinal=2,frameOrdinal=3,bodyHash=_digest(payload))
        subprocess.run(['node','--input-type=module','-e',script],input=_json(dict(body=payload,grant=g)),check=True)

    def test_registered_app_catalog_signed_exact_and_no_path_args_or_unapproved_fields(self):
        png=image(size=(50,40));apps=({'id':'fictional-viewer.desktop','name':'Fictional Viewer','categories':['Utility','Viewer']},)
        facts=dict(width=50,height=40,ordinal=1,after_action=False,available_apps=apps)
        payload=_body('fictional registered app goal',png,facts,()).decode();content=json.loads(json.loads(payload)['messages'][1]['content'][0]['text'])
        self.assertEqual(content['availableApps'],list(apps))
        for bad in ({**apps[0],'id':'/bin/sh'},{**apps[0],'args':['--flag']},{**apps[0],'name':'Password manager'}):
            with self.assertRaises(NativeUnavailable):_body('fictional',png,dict(facts,available_apps=(bad,)),())
        if not shutil.which('node'):self.skipTest('Node unavailable')
        module=(Path(__file__).resolve().parents[2]/'packages/dsh-ordinary/root-desktop-visual-carrier.mjs').as_uri()
        script=f"""import {{verifyDesktopVisionBody}} from {json.dumps(module)};
import fs from 'node:fs';import {{createHash}} from 'node:crypto';
const d=JSON.parse(fs.readFileSync(0,'utf8'));if(!verifyDesktopVisionBody(d.body,d.grant))process.exit(2);
const msg=JSON.parse(d.body);const user=JSON.parse(msg.messages[1].content[0].text);user.availableApps[0].args=['--flag'];
msg.messages[1].content[0].text=JSON.stringify(user);const bad=JSON.stringify(msg);
if(verifyDesktopVisionBody(bad,{{...d.grant,bodyHash:createHash('sha256').update(bad).digest('hex')}}))process.exit(3);"""
        g=dict(goalHash=_digest('fictional registered app goal'),ordinal=1,frameOrdinal=1,bodyHash=_digest(payload))
        subprocess.run(['node','--input-type=module','-e',script],input=_json(dict(body=payload,grant=g)),check=True)

    def test_trusted_observation_and_existing_focus_modes_cannot_request_other_input(self):
        from .official_desktop_vision import _mode_decision_allowed
        from .full_desktop import DesktopDecision
        p=image(size=(50,40));f=dict(width=50,height=40,ordinal=1,after_action=False)
        obs=dict(f,observe_only=True)
        apps=dict(f,existing_focus_only=True,available_apps=({'id':'fictional-viewer.desktop','name':'Fictional Viewer','categories':['Utility']},))
        self.assertFalse(_mode_decision_allowed(DesktopDecision('action','none','click 10 20',''),obs))
        self.assertFalse(_mode_decision_allowed(DesktopDecision('action','none','press super',''),apps))
        self.assertTrue(_mode_decision_allowed(DesktopDecision('action','none','open "fictional-viewer.desktop"',''),apps))
        self.assertTrue(_mode_decision_allowed(DesktopDecision('done','none','','fictional'),obs))
        with self.assertRaises(NativeUnavailable):_body('fictional',p,dict(obs,available_apps=apps['available_apps']),())
        with self.assertRaises(NativeUnavailable):_body('fictional',p,dict(f,after_app_focus='matched'),())
        if not shutil.which('node'):self.skipTest('Node unavailable')
        module=(Path(__file__).resolve().parents[2]/'packages/dsh-ordinary/root-desktop-visual-carrier.mjs').as_uri()
        script=f"""import {{verifyDesktopVisionBody,desktopDecisionAllowedForContext}} from {json.dumps(module)};import fs from 'node:fs';
const d=JSON.parse(fs.readFileSync(0,'utf8'));
for(const x of d){{
 if(!verifyDesktopVisionBody(x.body,x.grant))process.exit(2)
 const c=JSON.parse(JSON.parse(x.body).messages[1].content[0].text)
 const click={{kind:'action',command:'click 10 20'}},open={{kind:'action',command:'open "fictional-viewer.desktop"'}},done={{kind:'done',command:''}}
 if(desktopDecisionAllowedForContext(click,c)||!desktopDecisionAllowedForContext(done,c))process.exit(3)
 if(desktopDecisionAllowedForContext(open,c)!==(c.existingFocusOnly===true))process.exit(4)
}}"""
        rows=[]
        for facts in (obs,apps):
            payload=_body('fictional',p,facts,()).decode()
            rows.append(dict(body=payload,grant=dict(goalHash=_digest('fictional'),ordinal=1,frameOrdinal=1,bodyHash=_digest(payload))))
        subprocess.run(['node','--input-type=module','-e',script],input=_json(rows),check=True)

    def test_history_has_no_fixed_count_and_preserves_complete_latest_receipt(self):
        png=image();facts=dict(width=1920,height=1080,ordinal=300,after_action=True)
        short=tuple({'state':'readback_verified','command':f'click {100+i} 100'} for i in range(25))+({'state':'submitted','command':'press ctrl+tab'},)
        txt=lambda payload:json.loads(json.loads(payload)['messages'][1]['content'][0]['text'])
        c=txt(_body('fictional long task',png,facts,short))
        self.assertEqual(c['history'],list(short));self.assertEqual((c['totalActions'],c['earlierRetained']),(26,0))
        long=tuple({'state':'readback_not_applied' if i%4==0 else 'readback_verified','command':'type "'+('字'*1000)+str(i)+'"'} for i in range(90))+({'state':'submitted','command':'drag 10 12 200 220'},)
        payload=_body('fictional long task',png,facts,long);c=txt(payload)
        self.assertGreater(c['earlierRetained'],0);self.assertGreater(len(c['history']),12)
        self.assertEqual(c['totalActions'],91);self.assertEqual(c['history'],list(long[c['earlierRetained']:]))
        self.assertEqual(c['history'][-1],long[-1]);self.assertEqual(c['earlierRetained'],c['earlierVerified']+c['earlierNotApplied'])
        if shutil.which('node'):
            module=(Path(__file__).resolve().parents[2]/'packages/dsh-ordinary/root-desktop-visual-carrier.mjs').as_uri()
            script=f"import {{verifyDesktopVisionBody}} from {json.dumps(module)};import fs from 'node:fs';const d=JSON.parse(fs.readFileSync(0,'utf8'));if(!verifyDesktopVisionBody(d.body,d.grant))process.exit(2);"
            g=dict(goalHash=_digest('fictional long task'),ordinal=92,frameOrdinal=300,bodyHash=_digest(payload))
            subprocess.run(['node','--input-type=module','-e',script],input=_json(dict(body=payload.decode(),grant=g)),stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,check=True)

    def setUp(self):
        self.root=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve();self.secret='a'*64
        self.ordinary=OfficialOrdinaryLink(self.root,self.secret,object(),fixture=True)
        self.addCleanup(self.ordinary.close);self.model=OfficialRootModelLink(self.ordinary);self.link=OfficialDesktopVisionLink(self.model)
        def ready(name,fields):
            p=self.root/(name+'-ready.json');p.write_bytes(_json(fields));p.chmod(0o600)
        ready('root-model',{'kind':'root-model-ready','proof':_mac(self.secret,['kouwen-root-model-ready-v1',self.root.name])})
        ready(_KIND,{'kind':_KIND+'-ready','configured':True,'proof':_mac(self.secret,[_DOMAIN+'-ready-v1',self.root.name,True])})
        self.app=Assistant(self.root/'state.sqlite3');self.intent=RootIntent('2'*24,'fictional task request',visual=True)
        self.prop=self.intent.parse('{"kind":"visual","goal":"fictional multi-app task"}');self.task=delegation.start(self.app,'fictional',self.prop.goal)
        self.addCleanup(delegation.revoke,self.app,self.task);self.peers=[];self.staged=[];self.posts=[];self.bad=False
        outer=self
        class Peer:
            def __init__(self,g):
                self.g=g;self.q=[];self.closed=False;self.fields=[v for k,v in g.items() if k!='mac']
                outer.assertEqual(g['mac'],_mac(outer.secret,[_DOMAIN+'-grant-v1',*self.fields]))
                self.push(dict(kind=_KIND+'-local-ready',nonce=g['nonce'],requestId=g['requestId'],proof=_mac(outer.secret,[_DOMAIN+'-local-ready-v1',*self.fields])))
            def push(self,d):self.q.append(_json(d)+b'\n')
            def recv(self,n):return self.q.pop(0)
            def settimeout(self,*_):pass
            def sendall(self,data):
                v=json.loads(data);g=self.g
                if v['kind']==_KIND+'-body':
                    outer.assertEqual(_digest(v['payloadJson']),g['bodyHash']);b=json.loads(v['payloadJson']);outer.assertEqual(b['model'],'deepseek-flash')
                    f=json.loads(b['messages'][1]['content'][0]['text']);outer.assertEqual((f['width'],f['height']),(1920,1080));outer.staged.append((g['ordinal'],g['frameOrdinal']))
                    ns=str(time.monotonic_ns());self.push(dict(kind=_KIND+'-task-ready',nonce=g['nonce'],requestId=g['requestId'],clockNs=ns,proof=_mac(outer.secret,[_DOMAIN+'-task-ready-v1',*self.fields,ns])))
                else:
                    outer.assertEqual(v['kind'],_KIND+'-send');outer.assertNotIn('payloadJson',v);outer.assertGreater(int(v['deadlineNs']),time.monotonic_ns());outer.posts.append(g['ordinal'])
                    outer.assertEqual(v['proof'],_mac(outer.secret,[_DOMAIN+'-send-v1',g['nonce'],g['requestId'],g['bodyHash'],v['deadlineNs']]))
                    commands=['click 100 100','press ctrl+tab','scroll 140 160 0 120','drag 10 20 30 40']
                    idx=len(outer.posts)-1
                    decision=dict(kind='action' if idx<len(commands) else 'done',previous='none' if not idx else 'verified',command=commands[idx] if idx<len(commands) else '',summary='fictional result')
                    body=json.dumps({'choices':[{'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(decision)}}]})
                    proof=_mac(outer.secret,[_DOMAIN+'-result-v1',g['nonce'],g['requestId'],_digest(body)]) if not outer.bad else '0'*64
                    self.push(dict(kind=_KIND+'-result',nonce=g['nonce'],requestId=g['requestId'],bodyJson=body,proof=proof))
            def shutdown(self,*_):self.closed=True
            def close(self):self.closed=True
        class Listener:
            def bind(self,path):Path(path).touch()
            def listen(self,*_):pass
            def settimeout(self,*_):pass
            def accept(self):
                peer=Peer(json.loads((outer.root/(_KIND+'-grant.json')).read_text()));outer.peers.append(peer);return peer,None
            def close(self):pass
        self.enterContext(patch.object(self.ordinary,'available',return_value=True))
        self.enterContext(patch.object(self.ordinary,'_same_peer',side_effect=lambda p:p in self.peers and not p.closed))
        self.enterContext(patch('desktop.dsh_visual.official_desktop_vision.socket.socket',side_effect=lambda *_:Listener()))
    def ask(self):return self.link.bind(self.app,self.task,(self.intent,self.prop)).start(threading.Event(),lambda:delegation.current(self.app,self.task))
    def test_original_root_signed_actual_python_transport_does_not_cap_two_or_reject_same_pixels(self):
        ask=self.ask();png=image();history=[]
        for idx,ordinal in enumerate((8,19,30,41,52)):
            d=ask(png,dict(width=1920,height=1080,ordinal=ordinal,after_action=bool(idx)),tuple(history))
            if idx:self.assertEqual(d.previous,'verified');history[-1]['state']='readback_verified'
            if d.kind=='action':history.append({'state':'submitted','command':d.command})
        self.assertEqual(d.kind,'done');self.assertEqual(self.posts,[1,2,3,4,5]);self.assertEqual(self.staged,[(1,8),(2,19),(3,30),(4,41),(5,52)])
        with self.assertRaises(NativeUnavailable):ask(png,dict(width=1920,height=1080,ordinal=55,after_action=False),())
        self.assertFalse((self.root/(_KIND+'-sock')).exists());self.assertFalse((self.root/(_KIND+'-grant.json')).exists());self.assertFalse((self.root/(_KIND+'.sock')).exists())
    def test_unknown_result_or_replayed_frame_never_resends(self):
        ask=self.ask();png=image();self.bad=True
        with self.assertRaises(NativeUnavailable):ask(png,dict(width=1920,height=1080,ordinal=12,after_action=False),())
        with self.assertRaises(NativeUnavailable):ask(png,dict(width=1920,height=1080,ordinal=13,after_action=False),())
        self.assertEqual(self.posts,[1]);self.assertFalse((self.root/(_KIND+'-grant.json')).exists())
