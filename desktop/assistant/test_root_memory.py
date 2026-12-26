"""Original Host/SQLite + synthetic selected model; no real data or API."""
import hashlib,json,sqlite3,threading
from unittest import TestCase
from unittest.mock import patch

from .session import Assistant
from .official_memory import ExistingMemoryAssistant,execute
from . import delegation
from .test_independent_root_host import RootHost,_Model
from .test_official_ordinary_voice_host import VoiceHost
from .test_official_ordinary_voice import Peer as SpeechPeer
from .official_desktop_link import _json,_mac


class MemoryHost(RootHost):
    def notes(self):
        with sqlite3.connect(self.app.path) as db:
            return db.execute("SELECT id,body FROM notes ORDER BY id").fetchall()
    def m0(self,op,**kw):
        st=self.app.path.stat()
        return execute(dict(profile=str(self.app.path),identity=[str(st.st_dev),str(st.st_ino)],op=op,**kw))
    def test_root_memory_four_operations_same_original_m0_and_no_extra_dsh_or_context(self):
        self.command("do a fictional independent work",dict(kind="delegate",goal="fictional work"))
        task=self.h._dsh_task;self.assertIsNotNone(task)
        self.command("虚构星湾偏好蓝色，记住",dict(kind="remember",fact="虚构星湾偏好蓝色"))
        self.assertIn("保存第 1 条",self.h.detail)
        self.assertEqual(self.notes(),[(1,"虚构星湾偏好蓝色")])
        self.assertEqual(self.m0("find",query="虚构星湾",reveal=True)["fact"]["source"],"explicit_local_save")
        # The pre-existing M0 path sees the same saved note after an
        # independent reopen; the root owns it, not a DSH conversation.
        self.command("你还记得虚构星湾偏好吗？",dict(kind="recall",query="虚构星湾偏好"))
        self.assertIn("虚构星湾偏好蓝色",self.h.snapshot(native=True)["detail"])
        self.assertIn("明确本机保存",self.h.detail)
        self.command("把关于虚构星湾的那条记忆改成：虚构星湾偏好铜色",dict(kind="correct_memory",query="虚构星湾",fact="虚构星湾偏好铜色"))
        self.assertEqual(self.notes(),[(1,"虚构星湾偏好铜色")]);self.assertIn("更正第 1 条",self.h.detail)
        self.command("查找记忆：虚构星湾",dict(kind="recall",query="虚构星湾"))
        self.assertIn("明确本机更正",self.h.detail);self.assertIn("虚构星湾偏好铜色",self.h.detail)
        self.command("ordinary unrelated conversation",dict(kind="reply",message="fictional unrelated"))
        self.assertNotIn("虚构星湾偏好铜色",json.dumps(self.m.inputs[-1]["payload"],ensure_ascii=False))
        self.command("忘记关于虚构星湾的记忆",dict(kind="forget",query="虚构星湾"))
        self.assertIn("已忘记第 1 条",self.h.detail)
        self.assertEqual(self.notes(),[]);self.assertEqual(self.m0("show",id=1)["status"],"missing")
        self.assertEqual(len(self.peers),1);self.assertIs(self.h._dsh_task,task)
        self.assertTrue(delegation.current(self.app,task))
        self.assertEqual(self.recent(),[]) # original forget clears recent
        with sqlite3.connect(self.app.path) as db:self.assertEqual(db.execute("SELECT count(*) FROM note_explicit_meta").fetchone(),(0,))

    def test_questions_unclear_saves_and_multiple_matches_never_modify_or_disclose(self):
        self.command("记住了吗？",dict(kind="remember",fact="了吗"))
        self.assertEqual(self.notes(),[]);self.assertIn("没有更改",self.h.detail)
        self.command("我们讨论虚构普通文字",dict(kind="remember",fact="虚构普通文字"))
        self.assertEqual(self.notes(),[])
        self.app.handle("记住：虚构星湾甲资料")
        self.app.handle("记住：虚构星湾乙资料")
        self.command("查找记忆：虚构星湾",dict(kind="recall",query="虚构星湾"))
        self.assertIn("多条",self.h.detail)
        self.assertNotIn("甲资料",self.h.detail);self.assertNotIn("乙资料",self.h.detail)
        self.command("忘记关于虚构星湾的记忆",dict(kind="forget",query="虚构星湾"))
        self.assertIn("多条",self.h.detail)
        self.command("可以忘记虚构星湾甲资料吗？",dict(kind="forget",query="虚构星湾甲资料"))
        self.command("忘记所有记忆",dict(kind="forget",query="所有"))
        self.assertEqual(self.notes(),[(1,"虚构星湾甲资料"),(2,"虚构星湾乙资料")])
        self.assertEqual(self.peers,[])

    def test_numbered_edit_requires_current_view_not_model_guess_or_old_epoch(self):
        self.app.handle("记住：虚构旧铜色")
        self.command("把第1条记忆改成：虚构新金色",dict(kind="correct_memory",query="第1条",fact="虚构新金色"))
        self.assertEqual(self.notes(),[(1,"虚构旧铜色")]);self.assertIn("先",self.h.detail)
        self.command("查看第1条记忆",dict(kind="recall",query="第1条"))
        self.assertIn("虚构旧铜色",self.h.detail)
        self.command("把第1条记忆改成：虚构新金色",dict(kind="correct_memory",query="第1条",fact="虚构新金色"))
        self.assertEqual(self.notes(),[(1,"虚构新金色")])
        self.command("查看第1条记忆",dict(kind="recall",query="第1条"))
        self.app.handle("记住：虚构另项")
        self.command("忘记第1条记忆",dict(kind="forget",query="第1条"))
        self.assertEqual(self.notes(),[(1,"虚构新金色"),(2,"虚构另项")])
        self.command("查看第1条记忆",dict(kind="recall",query="第1条"))
        self.command("忘记第1条记忆",dict(kind="forget",query="第1条"))
        self.assertEqual(self.notes(),[(2,"虚构另项")]);self.assertEqual(self.peers,[])

    def test_actual_write_transaction_rejects_stale_root_after_prior_check(self):
        real=ExistingMemoryAssistant.mutate
        def race(a,*args,**kwargs):
            self.app.handle("记住：虚构并发实际新epoch")
            return real(a,*args,**kwargs)
        with patch.object(ExistingMemoryAssistant,"mutate",race):
            self.command("记住：不应写的虚构旧候选",dict(kind="remember",fact="不应写的虚构旧候选"))
        self.assertEqual(self.notes(),[(1,"虚构并发实际新epoch")]);self.assertIn("变更",self.h.detail)
        self.assertEqual(self.peers,[])

    def test_actual_original_precommit_authority_retirement_rolls_back_record_and_epoch(self):
        from .root_memory import RootMemory
        real=RootMemory._gate
        def retire(memory,job,db,stage):
            if stage=="write_commit":
                self.assertEqual(db.execute("SELECT body FROM notes").fetchall(),[("虚构事务内候选",)])
                self.assertEqual(db.execute("SELECT epoch FROM chat_epoch").fetchone(),(job.epoch+1,))
                self.allowed=False
            return real(memory,job,db,stage)
        with patch.object(RootMemory,"_gate",retire):
            self.command("记住：虚构事务内候选",dict(kind="remember",fact="虚构事务内候选"))
        self.assertEqual(self.notes(),[]);self.assertIn("变更",self.h.detail)
        with sqlite3.connect(self.app.path) as db:
            self.assertEqual(db.execute("SELECT epoch FROM chat_epoch").fetchone(),(0,))
            self.assertEqual(db.execute("SELECT name FROM sqlite_master WHERE name='note_explicit_meta'").fetchall(),[])
        self.assertEqual(self.peers,[])

    def test_saved_note_survives_new_root_and_english_explicit_operations(self):
        from desktop.qa.native_official_companion_text import CompanionHost
        from .official_ordinary_link import OfficialOrdinaryLink
        self.command("Please remember that fictional sky is teal",dict(kind="remember",fact="fictional sky is teal"))
        self.assertEqual(self.notes(),[(1,"fictional sky is teal")])
        self.h.begin_shutdown()
        pair=self.root/"another-pair";pair.mkdir(mode=0o700)
        link=OfficialOrdinaryLink(pair,"b"*64,object(),fixture=True)
        new=CompanionHost(Assistant(self.app.path),dsh=link,dsh_text_only=True,plain_keyboard=True,dsh_project_name="fictional")
        self.addCleanup(new.begin_shutdown);self.addCleanup(link.close)
        model=_Model()
        self.assertTrue(new.bind_independent_root(model,authorized=lambda:True,authorize_dsh=lambda *_:False,
                                                 share_recent=True,share_task=True))
        self.h,self.m=new,model
        self.command("Do you remember fictional sky?",dict(kind="recall",query="fictional sky"))
        self.assertIn("fictional sky is teal",new.detail)
        self.command("Please correct my saved memory about fictional sky to fictional sky is gold.",
            dict(kind="correct_memory",query="fictional sky",fact="fictional sky is gold"))
        self.assertEqual(self.notes(),[(1,"fictional sky is gold")])
        self.command("Please forget my saved memory about fictional sky.",dict(kind="forget",query="fictional sky"))
        self.assertEqual(self.notes(),[]);self.assertEqual(self.peers,[])

    def test_actual_read_and_snapshot_reject_changed_note_without_revival(self):
        self.app.handle("记住：虚构初始资料")
        real=ExistingMemoryAssistant.query
        def race(a,*args,**kwargs):
            result=real(a,*args,**kwargs)
            self.app.handle("把第1条记忆改成：虚构修订资料")
            return result
        with patch.object(ExistingMemoryAssistant,"query",race):
            self.command("查找记忆：虚构初始",dict(kind="recall",query="虚构初始"))
        self.assertNotIn("虚构初始资料",self.h.snapshot(native=True)["detail"])
        self.command("查找记忆：虚构修订",dict(kind="recall",query="虚构修订"))
        self.assertIn("虚构修订资料",self.h.snapshot(native=True)["detail"])
        self.app.handle("把第1条记忆改成：虚构再次更正")
        self.assertNotIn("虚构修订资料",self.h.snapshot(native=True)["detail"])
        self.app.handle("把第1条记忆改成：虚构修订资料")
        self.assertNotIn("虚构修订资料",self.h.snapshot(native=True)["detail"])
        self.command("查找记忆：虚构修订",dict(kind="recall",query="虚构修订"))
        self.assertIn("虚构修订资料",self.h.snapshot(native=True)["detail"])

    def test_stop_held_model_prevents_even_local_note_mutation(self):
        self.m.release=threading.Event();self.m.results.append(dict(kind="remember",fact="虚构待取消"))
        self.assertTrue(self.h.command(dict(kind="text",text="请记住：虚构待取消")))
        self.assertTrue(self.m.entered.wait(1))
        self.assertTrue(self.h.command(dict(kind="stop",localReplyId=self.h.snapshot(native=True)["localReplyId"])))
        self.m.release.set();self.finish()
        self.assertEqual(self.notes(),[]);self.assertEqual(self.peers,[])

    def test_same_exact_selected_profile_replacement_not_rebound(self):
        self.app.handle("记住：虚构旧资料")
        real=ExistingMemoryAssistant.query
        def race(a,*args,**kwargs):
            result=real(a,*args,**kwargs)
            self.app.path.rename(self.app.path.with_name("retired.sqlite"))
            Assistant(self.app.path).handle("记住：虚构新资料")
            return result
        with patch.object(ExistingMemoryAssistant,"query",race):
            self.command("查找记忆：虚构旧",dict(kind="recall",query="虚构旧"))
        self.assertNotIn("虚构旧资料",self.h.snapshot(native=True)["detail"])
        self.assertNotIn("虚构新资料",self.h.snapshot(native=True)["detail"])
        self.assertEqual(self.notes(),[(1,"虚构新资料")])


class MemoryVoiceHost(VoiceHost):
    def setUp(self):
        # Use the exact production selected state filename. Existing VoiceHost
        # is an actual ordered-PCM/scripted driver and signed fixture peer.
        with patch("desktop.assistant.test_official_ordinary_voice_host.Assistant",
                side_effect=lambda path:Assistant(path.with_name("state.sqlite3"))):
            super().setUp()
    def test_actual_original_voice_receipt_can_save_explicit_memory_without_dsh(self):
        m=_Model();self.assertTrue(self.host.bind_independent_root(m,authorized=lambda:True,authorize_dsh=lambda *_:True,
            share_recent=True,share_task=True))
        self.open()
        text="虚构语音星湾偏好暖金，记住"
        m.results.append(dict(kind="remember",fact="虚构语音星湾偏好暖金"))
        original=SpeechPeer.sendall
        def send(peer,audio):
            original(peer,audio)
            g=peer.g;goal=hashlib.sha256(text.encode()).hexdigest()
            peer.reply=_json(dict(kind="speech-final",nonce=g["nonce"],requestId=g["requestId"],frames=g["frames"],
                audioHash=g["audioHash"],goalHash=goal,text=text,
                proof=_mac(peer.link.secret,["kouwen-speech-final-v1",g["nonce"],g["requestId"],g["audioHash"],goal])))+b"\n"
        with patch.object(SpeechPeer,"sendall",send):
            self.say();self.settled(0)
        with sqlite3.connect(self.host.assistant.path) as db:
            self.assertEqual(db.execute("SELECT body FROM notes").fetchall(),[("虚构语音星湾偏好暖金",)])
        self.assertEqual(len(self.uploads),1);self.assertEqual(self.tasks,[])
        self.assertIn("保存第 1 条",self.host.detail)
        self.assertEqual(m.inputs[0]["payload"]["text"],text)


if __name__=="__main__":
    import unittest
    unittest.main()
