"""No devices or services. Exercise actual ingress, VAD boundary and ASR queue."""
import asyncio
import unittest

from computer_engine.speech.ingress import MEDIA_HEADER, MiniAudioIngress
from computer_engine.speech.pipeline import Cancel, SpeechPipeline, Transcript
from tests.test_speech_engine import Asr, Echo, PCM24, Vad, v, wait


def packet(seq, data=PCM24):
    return MEDIA_HEADER.pack(2, 0.1, seq) + data


class AudioContinuity(unittest.IsolatedAsyncioTestCase):
    def setup_pipeline(self, batches, asr):
        self.events = []
        self.frames = []
        self.vad = Vad(batches)

        def record(data):
            self.frames.append(data)
            return data

        self.pipeline = SpeechPipeline(
            mode="ordinary", emit=self.events.append, playback_echo=Echo(),
            text_echo=Echo(), vad=self.vad, asr=asr, resample=record,
            max_pending_finals=1)
        self.ingress = MiniAudioIngress(self.pipeline, source="websocket")
        self.ingress.enable()
        self.addAsyncCleanup(self.pipeline.close)

    async def test_no_splicing_or_replay_across_wrap(self):
        self.setup_pipeline([], Asr())
        send = self.ingress.on_binary
        await send(packet(0xfffffffe, bytes(480)))
        await send(packet(0, PCM24[:480]))  # missing ffffffff
        await send(packet(0, bytes(480)))  # duplicate
        await send(packet(0xffffffff))  # delayed
        await send(packet(1, PCM24[480:]))
        self.assertEqual(self.frames, [PCM24])

    async def test_gap_retires_only_interrupted_sentence(self):
        asr = Asr()
        self.setup_pipeline([[v("speech_start")], [v("speech_end")],
                             [v("speech_start"), v("speech_end")]], asr)
        for seq in (1, 3, 4):
            await self.ingress.on_binary(packet(seq))
        await wait(lambda: any(isinstance(e, Transcript) for e in self.events))
        self.assertEqual(len(asr.calls), 1)
        self.assertEqual(self.vad.resets, 1)
        self.assertEqual([e.id for e in self.events if isinstance(e, Cancel)],
                         [self.events[0].id])

    async def test_mute_while_full_discards_entire_old_vad_batch(self):
        entered, release = asyncio.Event(), asyncio.Event()

        class Slow(Asr):
            async def transcribe(self, pcm, rate):
                entered.set()
                try:
                    await release.wait()
                except asyncio.CancelledError:
                    # A transport can ignore cancellation until an external
                    # operation settles. The original late-result regression
                    # must still exercise that case.
                    await release.wait()
                return await super().transcribe(pcm, rate)

        pair = [v("speech_start"), v("speech_end")]
        asr = Slow()
        self.setup_pipeline([pair, pair, pair + pair, pair], asr)
        send = self.ingress.on_binary
        await send(packet(1))
        await asyncio.wait_for(entered.wait(), 1)
        await send(packet(2))
        blocked = asyncio.create_task(send(packet(3)))
        await asyncio.sleep(0)
        self.assertFalse(blocked.done())
        await self.ingress.disable()
        self.ingress.enable()
        count = len(self.events)
        release.set()
        await asyncio.wait_for(blocked, 1)
        self.assertEqual(len(self.events), count)
        await send(packet(1))
        await wait(lambda: any(isinstance(e, Transcript) for e in self.events))
        self.assertEqual(len(asr.calls), 2)
        self.assertEqual(sum(isinstance(e, Transcript) for e in self.events), 1)


class DeliveryContinuity(unittest.IsolatedAsyncioTestCase):
    async def test_mute_before_delivery_retracts_queued_finals_only(self):
        from computer_engine.runtime.ingress import Ingress, OwnerComputerRoute
        from computer_engine.runtime.speech_delivery import SpeechDelivery
        from computer_engine.speech.pipeline import SpeechStart

        wire, normal, errors = [], [], []

        async def send(kind, data):
            wire.append((kind, data))

        async def submit(text, *_):
            normal.append(text)

        async def unused(*args):
            errors.append(args)

        inlet = Ingress(OwnerComputerRoute(send), submit, unused, unused)
        delivery = SpeechDelivery(inlet, playback_stop=unused, publish_state=unused, on_error=unused)
        delivery.start()
        self.addAsyncCleanup(delivery.close)
        emit = delivery.emit
        inlet.select("computer")
        emit(SpeechStart("c", 0))
        await delivery.drain()
        emit(Transcript("c", 1, "old computer", True, 1))
        emit(Cancel("task-id", "task", "user_stop", 2), task_route="computer")
        inlet.select("normal")
        emit(SpeechStart("a", 3))
        emit(Transcript("a", 1, "old normal", True, 4))
        emit(Cancel(None, "speech", "mic_off", 5))
        emit(SpeechStart("fresh", 6))
        emit(Transcript("fresh", 1, "new", True, 7))
        await delivery.drain()
        self.assertEqual(normal, ["new"])
        self.assertEqual([k for k, _ in wire], ["kouwen.speech.start",
                         "kouwen.speech.cancel", "kouwen.speech.cancel"])
        self.assertEqual([d["scope"] for _, d in wire[1:]], ["task", "speech"])
        self.assertFalse(errors)

    async def test_one_cancel_keeps_other_sealed_turn(self):
        from computer_engine.runtime.ingress import Ingress, OwnerComputerRoute
        from computer_engine.runtime.speech_delivery import SpeechDelivery
        from computer_engine.speech.pipeline import SpeechStart

        delivered = []

        async def submit(text, *_):
            delivered.append(text)

        async def unused(*args):
            delivered.append("unexpected")

        inlet = Ingress(OwnerComputerRoute(unused), submit, unused, unused)
        d = SpeechDelivery(inlet, playback_stop=unused, publish_state=unused, on_error=unused)
        d.start()
        self.addAsyncCleanup(d.close)
        for uid in ("keep", "discard"):
            d.emit(SpeechStart(uid, 0))
            d.emit(Transcript(uid, 1, uid, True, 0))
        d.emit(Cancel("discard", "speech", "audio_gap", 1))
        await d.drain()
        self.assertEqual(delivered, ["keep"])
        self.assertFalse(inlet._utterances)
