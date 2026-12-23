"""Actual existing PointTurn/source timing, scripted PCM/ASR and local review only."""
import base64
from hashlib import sha256
import io
import time
from threading import Event,Thread
from types import SimpleNamespace
import unittest

from PIL import Image
from desktop.control.loop import Frame
from desktop.dsh_visual.reference_evidence import Bounds
from desktop.dsh_visual import test_point_voice as fixture


class LocalReview(unittest.TestCase):
    open=fixture.PointVoice.open
    frame=fixture.PointVoice.frame

    def prepare(self, *, missing=False, lifetime=2.):
        self.open()
        drafts=[]
        surface=self.board.surface
        for i,pcm in enumerate([fixture.QUIET]*3+[fixture.LOUD]*20+[fixture.QUIET]*fixture.SILENT_END):
            draft=self.frame(pcm)
            if draft is not None:drafts.append(draft)
            tick=time.monotonic_ns()
            self.assertTrue(self.board.clock_sample(self.owner,i+1,Bounds(tick,tick)))
            if i in (7,10) and not missing:
                self.assertTrue(self.board.pointer(self.owner,i+1,10,9))
            if i in (8,25):
                stamp=time.monotonic_ns();output=io.BytesIO()
                Image.new('RGB',(surface.width,surface.height),'white' if i==8 else 'navy').save(output,'PNG')
                f=Frame(output.getvalue(),surface.width,surface.height,surface.focus,
                        stamp/1e9,target_scope=surface.witness())
                self.assertTrue(self.board.observed(self.owner,f,Bounds(stamp,stamp)))
        draft,=drafts
        self.assertIsNone(self.turn.result())
        self.assertTrue(self.reader.resolve(draft,'read_only_reference',owner_current=lambda:True))
        self.page=object();self.owner_current=True
        self.owns=lambda turn,task,page:(self.owner_current and turn is self.turn and
                                        task is self.task and page is self.page)
        self.review=self.turn.begin_pair_review(self.task,self.page,time.monotonic()+lifetime,self.owns)

    def valid(self):
        v=self.review.view(self.task,self.page)
        self.assertIsNotNone(v)
        return v

    @staticmethod
    def selection(v):
        return tuple((p['role'],p['ordinal'],p['sha256']) for p in v['images'])

    @staticmethod
    def image(p):
        data=base64.b64decode(p['image'].split(',',1)[1],validate=True)
        assert sha256(data).hexdigest()==p['sha256']
        with Image.open(io.BytesIO(data)) as im:return im.copy()

    def test_original_composite_and_exact_roles_no_upload_permit(self):
        self.prepare()
        self.assertIsNotNone(self.review)
        v=self.valid()
        self.assertEqual(v['status'],'offered')
        self.assertEqual((v['taskId'],v['revision']),(self.task.task_id,self.task.revision))
        old,new=[self.image(p) for p in v['images']]
        self.assertEqual([p['role'] for p in v['images']],['speaking','current'])
        self.assertLess(v['images'][0]['ordinal'],v['images'][1]['ordinal'])
        with Image.open(io.BytesIO(self.turn.result())) as composite:
            self.assertEqual(composite.size,(162,40))
            self.assertEqual(old.tobytes(),composite.crop((0,0,80,40)).tobytes())
            self.assertEqual(new.tobytes(),composite.crop((82,0,162,40)).tobytes())
        self.assertEqual(old.getpixel((0,0)),(255,255,255))
        self.assertEqual(new.getpixel((0,0)),(0,0,128))
        self.assertIn('没有发送',v['notice'])
        self.assertIsNone(self.review.confirmation(self.task,self.page))
        self.assertTrue(self.review.decide(self.task,self.page,v['reviewId'],'confirm_both',self.selection(v)))
        receipt=self.review.confirmation(self.task,self.page)
        self.assertEqual(receipt.roles,self.selection(v))
        self.assertEqual(receipt.status,'confirmed_local_only')
        self.assertIs(receipt.origin,self.turn.window.origin)
        self.assertEqual(self.valid()['status'],'confirmed_local_only')
        self.assertFalse(self.review.decide(self.task,self.page,v['reviewId'],'confirm_both',self.selection(v)))
        self.assertIsNone(self.turn.begin_pair_review(self.task,self.page,time.monotonic()+1.,self.owns))

    def test_wrong_page_and_equal_fields_task_never_read_or_decide(self):
        self.prepare();v=self.valid();other=object()
        task=SimpleNamespace(task_id=self.task.task_id,revision=self.task.revision)
        for wrong,pg in ((self.task,other),(task,self.page)):
            self.assertIsNone(self.review.view(wrong,pg))
            self.assertFalse(self.review.decide(wrong,pg,v['reviewId'],'confirm_both',self.selection(v)))
        self.assertEqual(self.valid()['reviewId'],v['reviewId'])
        self.assertTrue(self.review.decide(self.task,self.page,v['reviewId'],'reject'))
        self.assertIsNone(self.review.view(self.task,self.page))
        self.assertIsNone(self.review.confirmation(self.task,self.page))
        self.assertIsNone(self.review._images)

    def test_role_swap_is_not_a_confirmation(self):
        self.prepare();v=self.valid()
        self.assertFalse(self.review.decide(self.task,self.page,v['reviewId'],'confirm_both',
                                           tuple(reversed(self.selection(v)))))
        self.assertIsNone(self.review.view(self.task,self.page))
        self.assertIsNone(self.review.confirmation(self.task,self.page))

    def test_exact_bool_alias_is_not_an_ordinal(self):
        self.prepare();v=self.valid()
        rows=self.selection(v);self.assertEqual(rows[0][1],1)
        self.assertFalse(self.review.decide(self.task,self.page,v['reviewId'],'confirm_both',
                                            ((rows[0][0],True,rows[0][2]),rows[1])))
        self.assertIsNone(self.review.confirmation(self.task,self.page))

    def test_new_source_frame_invalidates_pair_without_reacquire(self):
        self.prepare();v=self.valid()
        now=time.monotonic_ns();surface=self.board.surface
        out=io.BytesIO();Image.new('RGB',(surface.width,surface.height),'red').save(out,'PNG')
        frame=Frame(out.getvalue(),surface.width,surface.height,surface.focus,
                    now/1e9,target_scope=surface.witness())
        self.assertTrue(self.board.observed(self.owner,frame,Bounds(now,now)))
        self.assertIsNone(self.review._images)  # retired at actual new source frame, not next read
        self.assertFalse(self.review.decide(self.task,self.page,v['reviewId'],'confirm_both',self.selection(v)))
        self.assertIsNone(self.review.view(self.task,self.page))
        self.assertIsNone(self.review._images)

    def test_source_retirement_immediately_clears_confirmation_and_images(self):
        self.prepare();v=self.valid()
        self.assertTrue(self.review.decide(self.task,self.page,v['reviewId'],'confirm_both',self.selection(v)))
        self.turn.close()
        self.assertIsNone(self.review._images)
        self.assertIsNone(self.review.confirmation(self.task,self.page))
        self.assertIsNone(self.turn.begin_pair_review(self.task,self.page,time.monotonic()+1.,self.owns))

    def test_page_loss_is_permanent_even_if_later_restored(self):
        self.prepare();v=self.valid()
        self.present=False
        self.assertFalse(self.review.decide(self.task,self.page,v['reviewId'],'confirm_both',self.selection(v)))
        self.present=True
        self.assertIsNone(self.review.view(self.task,self.page))
        self.assertIsNone(self.review.confirmation(self.task,self.page))

    def test_deadline_is_not_extended_by_view_or_choice(self):
        self.prepare(lifetime=.2);v=self.valid()
        time.sleep(.25)
        self.assertFalse(self.review.decide(self.task,self.page,v['reviewId'],'confirm_both',self.selection(v)))
        self.assertIsNone(self.review.view(self.task,self.page))
        self.assertIsNone(self.review._images)

    def test_missing_pointer_cannot_open_review(self):
        self.prepare(missing=True)
        self.assertIsNone(self.review)
        self.assertIsNone(self.turn.result())

    def test_exact_two_fresh_challenges_and_no_blocking_in_projection(self):
        self.prepare()
        visits=[]
        def presence():
            visits.append(True)
            return self.present
        self.turn.present=presence
        v=self.valid()
        self.assertTrue(self.review.projection_live())
        self.assertEqual(len(visits),1)
        self.assertEqual(self.valid(),v)
        self.assertEqual(len(visits),1)
        self.assertTrue(self.review.decide(self.task,self.page,v['reviewId'],'confirm_both',self.selection(v)))
        self.assertFalse(self.review.projection_live())
        self.assertIsNotNone(self.review.confirmation(self.task,self.page))
        self.assertEqual(self.valid()["status"],"confirmed_local_only")
        self.assertEqual(len(visits),2)

    def test_pending_choice_is_one_shot_and_source_loss_cannot_revive_it(self):
        self.prepare()
        v=self.valid();entered,release=Event(),Event()
        replies=[]
        def presence():
            entered.set();release.wait(1.)
            return True
        self.turn.present=presence
        worker=Thread(target=lambda:replies.append(self.review.decide(
            self.task,self.page,v['reviewId'],'confirm_both',self.selection(v))))
        worker.start()
        try:
            self.assertTrue(entered.wait(1.))
            self.assertFalse(self.review.projection_live())
            self.assertFalse(self.review.decide(self.task,self.page,v['reviewId'],'confirm_both',self.selection(v)))
            self.turn.close()
        finally:
            release.set();worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(replies,[False])
        self.assertIsNone(self.review.confirmation(self.task,self.page))

    def test_reject_does_not_wait_on_another_confirmation(self):
        self.prepare();v=self.valid()
        def forbidden():raise AssertionError('reject must not ask permission')
        self.turn.present=forbidden
        self.assertTrue(self.review.decide(self.task,self.page,v['reviewId'],'reject'))
        self.assertFalse(self.review.projection_live())
