"""Actual upstream session disconnect: no busy latch or stale wait.
Freefall tests/test_client_disconnect.py:1-51, test_disconnect_cleanup.py:1-49.
No socket, OS, provider or screen is opened; simulated disconnect only.
"""
import asyncio,unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock,Mock
from websockets.exceptions import ConnectionClosedOK
from freefall.config import Config
from computer_engine.runtime.session import ComputerSession
class DisconnectRegression(unittest.IsolatedAsyncioTestCase):
 def session(self):
  s=ComputerSession(Config(provider='fake',decider='fake',log_sessions=False),ws=object())
  s.emit=AsyncMock();return s
 async def waiting(self,s,key,kind,limit):
  t=asyncio.create_task(s.request(key,kind,limit,cmds=[]))
  async with asyncio.timeout(1):
   while not s.pending:await asyncio.sleep(0)
  return t
 async def test_disconnect_releases_all_types_of_pending_requests_promptly(self):
  for kind,limit in [('computer.commands',30),('ax.query',2),('computer.confirm',60)]:
   with self.subTest(kind=kind):
    s=self.session();t=await self.waiting(s,'k1',kind,limit);await asyncio.wait_for(s.close(),1)
    self.assertIsNone(await asyncio.wait_for(t,1));self.assertFalse(s.pending)
 async def test_prior_received_ack_survives_session_close(self):
  s=self.session();t=await self.waiting(s,'k2','computer.commands',30);s.resolve('k2',{'ok':True});await s.close()
  self.assertEqual(await asyncio.wait_for(t,1),{'ok':True})
 async def test_disconnect_cleanup_does_not_attempt_socket_send(self):
  socket=SimpleNamespace(send=AsyncMock(side_effect=ConnectionClosedOK(None,None)))
  s=ComputerSession(Config(provider='fake',decider='fake'),socket)
  live=SimpleNamespace(close=AsyncMock(),cancel_tools=Mock(return_value=[]),backend=SimpleNamespace(name='fake'))
  s.live=live;s.capture=SimpleNamespace(stop=Mock());s.telemetry=SimpleNamespace(close=Mock())
  await s.close();live.close.assert_awaited_once();s.capture.stop.assert_called_once();s.telemetry.close.assert_called_once();socket.send.assert_not_awaited()
 async def test_backend_close_failure_still_cleans_capture_telemetry(self):
  s=self.session();s.live=SimpleNamespace(close=AsyncMock(side_effect=RuntimeError('close failed')),cancel_tools=Mock())
  s.capture=SimpleNamespace(stop=Mock());s.telemetry=SimpleNamespace(close=Mock())
  with self.assertRaisesRegex(RuntimeError,'close failed'):await s.close()
  s.capture.stop.assert_called_once();s.telemetry.close.assert_called_once()
