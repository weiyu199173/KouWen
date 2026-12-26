"""Actual original Host + SQLite accepted reply + signed PCM reader and
real self-output gate, with fictional model/peer/native audio sink only."""
import json,threading,time,unittest
from unittest.mock import patch
from desktop.assistant import Assistant
from desktop.qa.native_official_companion_text import CompanionHost
from .test_official_clarification_tts import OfficialClarificationTtsTest,Output
from .official_clarification_tts import OfficialClarificationTtsLink
from desktop.voice.test_continuous import wait


class RootClarificationReadAloud(unittest.TestCase):
    def setUp(self):
        OfficialClarificationTtsTest.setUp(self)
        self.host=CompanionHost(Assistant(self.root/"fiction.sqlite3"),dsh=self.ordinary,
            dsh_text_only=True,plain_keyboard=True,dsh_project_name="fiction")
        self.addCleanup(self.host.begin_shutdown)
        self.enterContext(patch.object(self.ordinary,"available",return_value=True))
        self.assertTrue(self.host.bind_ordinary_voice(lambda:True))
        self.c=self.host._ordinary_voice
        self.kind="clarify"
        def model_run(intent,current):
            self.assertTrue(current())
            return {"kind":"root-model-text","status":"completed","text":json.dumps({"kind":self.kind,"message":self.text})}
        self.enterContext(patch.object(self.model,"run",side_effect=model_run))
        self.assertTrue(self.host.bind_independent_root(self.model,authorized=lambda:True,authorize_dsh=lambda *_:True))
        self.owner=self.host._independent_root
        # Preserve the actual controller's source/gate/output-release
        # behavior; just expose the fixture's existing peer witness.
        begin=self.c.begin_self_output;finish=self.c.end_self_output
        def begin_gate():
            self.gate_events.append("gate_begin")
            actual=begin();self.open=actual is not None;return actual
        def end_gate(token,known):
            self.gate_events.append(("gate_end",known))
            actual=finish(token,known)
            if actual:self.open=False
            return actual
        self.enterContext(patch.object(self.c,"begin_self_output",side_effect=begin_gate))
        self.enterContext(patch.object(self.c,"end_self_output",side_effect=end_gate))
        self.assertTrue(self.owner.bind_clarification_read_aloud(self.link,self.c))

    def test_only_actual_committed_question_streams_once_and_mic_off_remains_off(self):
        self.assertTrue(self.host.command(dict(kind="text",text="虚构需要澄清的目标")))
        self.assertTrue(wait(lambda:self.output is not None and self.output.closed and self.owner._clarification_reading is None))
        self.assertEqual(self.output.events,['begin',b'\x01\x00\x02\x00',('release',True)])
        self.assertEqual(self.host.detail,self.text)
        self.assertEqual(self.owner._last_reply[1],"clarify")
        self.assertFalse(self.c.capture_view()["active"])
        self.assertIsNone(self.c._self_output)
        self.assertEqual(len(self.link._spent),1)
        self.assertIsNone(self.host._dsh_task)
        self.kind="reply"
        self.assertTrue(self.host.command(dict(kind="text",text="虚构普通问答")))
        self.assertTrue(wait(lambda:self.owner._last_reply is not None and self.owner._last_reply[1]=="reply"))
        self.assertEqual(len(self.link._spent),1)
        self.assertIsNone(self.owner._clarification_reading)

    def test_legacy_long_question_stays_full_text_no_output(self):
        self.text="甲"*800
        self.assertTrue(self.host.command(dict(kind="text",text="虚构需要澄清的目标")))
        self.assertTrue(wait(lambda:self.owner._last_reply is not None and self.host.detail==self.text))
        self.assertEqual(self.host.detail,self.text)
        self.assertEqual(len(self.link._spent),0)
        self.assertIsNone(self.owner._clarification_reading)
        self.assertIsNone(self.output)

    def test_exact_current_question_stop_aborts_only_output(self):
        entered=threading.Event();released=threading.Event()
        class BlockingOutput(Output):
            def write(self,data,current):
                self.events.append(data);entered.set()
                released.wait(2)
                return current()
            def abort(self):
                super().abort();released.set()
        def factory():self.output=BlockingOutput(self);return self.output
        self.link._factory=factory
        self.assertTrue(self.host.command(dict(kind="text",text="虚构需要澄清的目标")))
        self.assertTrue(entered.wait(2))
        r=self.owner.clarification_view()
        self.assertEqual(r["id"],self.owner._last_reply[0])
        self.assertFalse(self.host.command(dict(kind="independent_clarification_stop",id="f"*24)))
        self.assertTrue(self.host.command(dict(kind="independent_clarification_stop",id=r["id"])))
        self.assertTrue(wait(lambda:self.owner._clarification_reading is None))
        self.assertIn("abort",self.output.events)
        self.assertIsNone(self.host._dsh_task)
        self.assertEqual(self.host.detail,self.text)
        self.assertFalse(self.c.capture_view()["active"])
        self.assertIsNone(self.c._self_output)

from .test_official_ordinary_voice_host import VoiceHost

class VoiceShortReplyReadAloud(VoiceHost):
    def test_actual_sealed_utterance_accepts_short_reply_before_speech_output(self):
        from .official_root_model import OfficialRootModelLink
        from .official_clarification_tts import OfficialClarificationTtsLink
        model=OfficialRootModelLink(self.link)
        self.enterContext(patch.object(model,"available",return_value=True))
        seen=[];inputs=[]
        def reply(intent,current):
            self.assertTrue(current());inputs.append(intent)
            return {"kind":"root-model-text","status":"completed","text":json.dumps({"kind":"reply","message":"甲"*800,"spoken":"虚构正常短答"})}
        self.enterContext(patch.object(model,"run",side_effect=reply))
        self.assertTrue(self.host.bind_independent_root(model,authorized=lambda:True,authorize_dsh=lambda *_:True))
        root=self.host._independent_root
        tts=OfficialClarificationTtsLink(model);self.enterContext(patch.object(tts,"available",return_value=True))
        def speak(req,text,current,stop,controller,*,progress,diagnostic,**kwargs):
            self.assertTrue(current())
            self.assertEqual(req,inputs[-1].request_id);self.assertEqual(text,"虚构正常短答")
            self.assertIs(controller,self.c);self.assertEqual(kwargs,{})
            seen.append((req,text));diagnostic("sink_started");progress("pcm_submitted");diagnostic("speaker_drained")
            return {"kind":"clarification-tts","status":"stream_ended"}
        self.enterContext(patch.object(tts,"run",side_effect=speak))
        self.assertTrue(root.bind_clarification_read_aloud(tts,self.c))
        self.open();self.say()
        self.assertTrue(wait(lambda:len(seen)==1 and root._clarification_reading is None,3))
        self.assertEqual(len(self.uploads),1);self.assertTrue(inputs[-1].voice_reply)
        self.assertEqual(self.host.detail,"甲"*800);self.assertEqual(root._tts_diagnostic["status"],"stream_ended")
        self.assertTrue(self.c.capture_view()["active"]);self.assertEqual(self.tasks,[])
