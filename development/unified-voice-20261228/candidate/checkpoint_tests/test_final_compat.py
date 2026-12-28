"""Exercise the new input contract against the private checkpoint fixtures."""
import asyncio
import unittest
import test_cloud_final as f


class FinalOnly(unittest.IsolatedAsyncioTestCase):
    async def test_old_native_waiter_never_enters_new_epoch(self):
        entered, release = asyncio.Event(), asyncio.Event()
        seen = []

        class Pipeline:
            def start(self): pass
            def resume_mic(self): pass
            async def cancel(self, **kwargs): pass
            async def feed_pcm24(self, pcm):
                seen.append(pcm[0])
                entered.set()
                await release.wait()

        ingress = f.MiniAudioIngress(Pipeline(), source="native")
        ingress.enable()
        self.addAsyncCleanup(ingress.disable)

        async def send(n):
            await ingress.on_native_pcm(bytes([n, 0]) * 480, seq=n)

        async with asyncio.timeout(2):
            first = asyncio.create_task(send(1))
            await entered.wait()
            old = asyncio.create_task(send(2))
            await asyncio.sleep(0)
            await ingress.disable()
            ingress.enable()
            release.set()
            await asyncio.gather(first, old)
            await send(3)
        self.assertEqual(seen, [1, 3])

    async def test_empty_echo_then_next(self):
        events = []
        echo = f.Echo()
        echo.note("echo", 0)
        asr = f.Asr(["  ", "echo", "next"])
        vad = f.Vad([[f.v("speech_start")], [f.v("speech_partial")],
                     [f.v("speech_end")]] * 3)
        p = f.SpeechPipeline(emit=events.append, vad=vad, asr=asr,
                             resample=f.resample_pcm16, playback_echo=f.Echo(), text_echo=echo)
        p.start()
        self.addAsyncCleanup(p.close)
        p.resume_mic()
        for index in range(3):
            await p.feed_pcm24(f.LOUD)
            await p.feed_pcm24(f.LOUD)
            await asyncio.sleep(0)
            self.assertEqual(len(asr.calls), index)
            await p.feed_pcm24(f.QUIET)
            await f.wait(lambda: sum(isinstance(e, (f.Cancel, f.Transcript))
                                     for e in events) == index + 1)
        self.assertEqual(len(asr.calls), 3)
        self.assertEqual([e.text for e in events if isinstance(e, f.Transcript)], ["next"])
        self.assertEqual(len({e.id for e in events if isinstance(e, f.Cancel)}), 2)
