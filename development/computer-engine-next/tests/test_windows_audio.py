import asyncio,unittest
from computer_engine.platform.windows_audio import windows_pcm16
class SD:
    def __init__(self):self.attempts=[];self.closed=[];self.callback=None;self.callbacks=[]
    def query_devices(self,device,kind):return {'default_samplerate':48000}
    def RawInputStream(self,**kw):
        self.attempts.append(kw['samplerate']);self.callback=kw['callback'];self.callbacks.append(self.callback);outer=self
        class Stream:
            def __enter__(self):
                if kw['samplerate']==24000:raise RuntimeError('unsupported fixture rate')
                self.callback=kw['callback'];self.callback(b'\x01\x00'*kw['blocksize'],kw['blocksize'],None,False);return self
            def __exit__(self,*_):outer.closed.append(kw['samplerate'])
            def close(self):outer.closed.append(kw['samplerate'])
        return Stream()
class AudioTest(unittest.IsolatedAsyncioTestCase):
    async def test_rate_negotiation_and_close(self):
        sd=SD();seen=[]
        def resample(pcm,src,dst):seen.append((len(pcm),src,dst));return pcm[::2]
        stream=windows_pcm16(_sd=sd,_resample=resample)
        try:
            result=await asyncio.wait_for(anext(stream),1)
            self.assertEqual(sd.attempts,[24000,48000]);self.assertEqual(seen,[(3840,48000,24000)]);self.assertEqual(len(result),1920)
        finally:await stream.aclose()
        self.assertEqual(sd.closed,[24000,48000])
    async def test_retired_candidate_callback_cannot_contaminate_new_stream(self):
        sd=SD();stream=windows_pcm16(_sd=sd,_resample=lambda p,*_:p)
        await asyncio.wait_for(anext(stream),1)
        sd.callbacks[0](b'old!',2,None,True)
        sd.callbacks[1](b'new!',2,None,False)
        self.assertEqual(await asyncio.wait_for(anext(stream),1),b'new!')
        await stream.aclose()
    async def test_gap_not_silent_replay(self):
        sd=SD();stream=windows_pcm16(_sd=sd,_resample=lambda p,*_:p)
        await asyncio.wait_for(anext(stream),1);sd.callback(b'\0\0',1,None,True)
        with self.assertRaisesRegex(RuntimeError,'lost audio'):await asyncio.wait_for(anext(stream),1)
        self.assertEqual(sd.attempts,[24000,48000]);self.assertEqual(sd.closed,[24000,48000])
if __name__=='__main__':unittest.main()
