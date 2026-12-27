import unittest,types
from computer_engine.runtime.ingress import Ingress,OwnerComputerRoute
def E(**kw):return types.SimpleNamespace(**kw)
class RouterTests(unittest.IsolatedAsyncioTestCase):
    def make(self):
        frames=[];normal=[];stops=[];allstop=[]
        async def send(k,d):frames.append((k,d.copy()))
        async def ns(t,i,c):normal.append((t,i,c))
        async def stop(i):stops.append(i)
        async def stopall():allstop.append(True)
        return Ingress(OwnerComputerRoute(send),ns,stop,stopall),frames,normal,stops,allstop
    async def test_normal_never_sends_to_computer(self):
        r,f,n,_,_=self.make()
        await r.speech_start(E(id="a"));await r.transcript(E(id="a",revision=1,text="x",final=False))
        await r.transcript(E(id="a",revision=2,text="weather",final=True))
        self.assertEqual(f,[]);self.assertEqual(n,[("weather","a",None)])
    async def test_selected_computer_routes_one_original_utterance(self):
        r,f,n,_,_=self.make();r.select("computer")
        await r.speech_start(E(id="a"));await r.transcript(E(id="a",revision=1,text="open",final=False))
        await r.speech_end(E(id="a"));await r.transcript(E(id="a",revision=2,text="open calc",final=True))
        await r.speech_start(E(id="a"));await r.transcript(E(id="a",revision=2,text="open calc",final=True))
        self.assertEqual(n,[]);self.assertEqual([x[0] for x in f],["kouwen.speech.start","kouwen.speech.transcript","kouwen.speech.end","kouwen.speech.transcript"])
    async def test_mode_change_after_start_preserves_route(self):
        r,f,n,_,_=self.make();await r.speech_start(E(id="a"));r.select("computer")
        await r.transcript(E(id="a",revision=1,text="old normal",final=True))
        self.assertEqual(n,[("old normal","a",None)]);self.assertEqual(f,[])
    async def test_explicit_selected_stop_does_not_use_current_mode(self):
        r,f,_,s,_=self.make();r.select("normal")
        await r.cancel(E(id="15",scope="task"),route="computer")
        self.assertEqual(s,[]);self.assertEqual(f,[("kouwen.speech.cancel",{"id":"15","scope":"task"})])
        with self.assertRaises(ValueError):await r.cancel(E(id="unknown",scope="task"))
    async def test_speech_cancel_drops_late_final(self):
        r,f,n,_,_=self.make();r.select("computer")
        await r.speech_start(E(id="a"));await r.cancel(E(id="a",scope="speech"))
        await r.speech_start(E(id="a"));await r.transcript(E(id="a",revision=1,text="late",final=True))
        self.assertEqual(n,[]);self.assertEqual([x[0] for x in f],["kouwen.speech.start","kouwen.speech.cancel"])
    async def test_explicit_exit_only_stops_computer(self):
        r,f,n,s,z=self.make();r.select("computer");await r.speech_start(E(id="a"))
        await r.exit_computer();await r.transcript(E(id="a",revision=1,text="late",final=True))
        self.assertEqual(r.mode,"normal");self.assertEqual(z,[True]);self.assertEqual(s,[]);self.assertEqual(n,[])
    async def test_text_routes_existing_owner_event(self):
        r,f,n,_,_=self.make();await r.submit_text("normal");r.select("computer");await r.submit_text("open browser")
        self.assertEqual(n,[("normal",None,None)]);self.assertEqual(f,[("input.text.append",{"text":"open browser","spoken":False})])
