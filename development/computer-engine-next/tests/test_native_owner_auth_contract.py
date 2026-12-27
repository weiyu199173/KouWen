"""Original Hub owner proof and per-launch nonce semantics, no real token.
Source upstream tests/test_owner_token.py:1-106,203-219. In-memory Hub fixture.
"""
import asyncio,json,unittest
from freefall import server
from freefall.config import Config
from computer_engine.runtime.session import ComputerSession
from tests.test_owner_runtime_e2e import FakeSocket,evt,TOKEN,NONCE,proof_fields,until

class NativeOwnerAuthContract(unittest.IsolatedAsyncioTestCase):
    def hub(self):return server.Hub(Config(provider='fake',decider='fake',log_sessions=False,app_notes=False),owner_token=TOKEN,session_factory=ComputerSession)
    async def test_nonowner_raw_token_bad_proof_and_wrong_role_never_start(self):
        fields=({}, {'owner_token':TOKEN}, {'owner_nonce':NONCE,'owner_proof':'0'*64},
                {'owner_nonce':NONCE,'owner_proof':server.owner_proof(TOKEN,server.OWNER_BRAIN_ROLE,NONCE)})
        for row in fields:
            with self.subTest(kind=tuple(row)):
                h=self.hub();ws=FakeSocket(evt('session.create',mode='dry-run',modes=['dry-run'],**row))
                await h.websocket(ws)
                self.assertEqual(ws.closed[0],1008)
                self.assertEqual(ws.events,[]);self.assertFalse(h.sessions)
    async def test_valid_owner_proof_and_nonce_replay_after_close(self):
        h=self.hub();ws=FakeSocket(evt('session.create',mode='dry-run',modes=['dry-run'],**proof_fields()))
        work=asyncio.create_task(h.websocket(ws))
        try:
            await until(lambda:bool(ws.events))
            self.assertEqual(ws.events[0]['type'],'session.created')
            self.assertEqual(ws.events[0]['data']['owner_proof'],server.owner_proof(TOKEN,server.OWNER_BRAIN_ROLE,NONCE))
            self.assertNotIn(TOKEN,json.dumps(ws.events));self.assertTrue(next(iter(h.sessions)).owner)
        finally:
            await ws.incoming.put(None);await asyncio.wait_for(work,3)
        replay=FakeSocket(evt('session.create',mode='dry-run',modes=['dry-run'],**proof_fields()))
        await h.websocket(replay)
        self.assertEqual(replay.closed[0],1008)
        self.assertFalse(h.sessions);self.assertEqual(replay.events,[])
