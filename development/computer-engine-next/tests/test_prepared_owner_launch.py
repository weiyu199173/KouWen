import unittest,os
from unittest.mock import patch
from contextlib import asynccontextmanager
from freefall import server
from freefall.config import Config
from computer_engine.runtime.session import ComputerSession
class Finished(Exception):pass
class Tests(unittest.IsolatedAsyncioTestCase):
 async def run_launch(self,env,explicit=None):
  seen=[]
  @asynccontextmanager
  async def listen(handler,*a,**k):seen.append(handler.__self__);yield None
  @asynccontextmanager
  async def context():yield None
  async def control(*a):return context()
  def done():raise Finished
  with patch.dict(os.environ,env,clear=True),patch.object(server,'listen',listen),patch.object(server,'socket_path',lambda p:None),patch.object(server,'_start_unix_control',control),patch.object(server,'_start_windows_control',control):
   with self.assertRaises(Finished):
    await server.serve('127.0.0.1',8765,Config(provider='fake',decider='fake',log_sessions=False),on_listening=done,session_factory=explicit)
   self.assertNotIn(server.OWNER_TOKEN_ENV,os.environ)
  self.assertEqual(len(seen),1);return seen[0]
 async def test_native_launcher_owner_selects_computer_session(self):
  hub=await self.run_launch({server.OWNER_TOKEN_ENV:'fixture-owner-token-0123456789abcdef'})
  self.assertTrue(hub.owner_only);self.assertIs(hub.session_factory,ComputerSession)
 async def test_legacy_no_owner_preserves_original(self):
  hub=await self.run_launch({})
  self.assertFalse(hub.owner_only);self.assertIs(hub.session_factory,server.Session)
 async def test_explicit_factory_not_overridden(self):
  class Explicit(server.Session):pass
  hub=await self.run_launch({server.OWNER_TOKEN_ENV:'fixture-owner-token-0123456789abcdef'},Explicit)
  self.assertTrue(hub.owner_only);self.assertIs(hub.session_factory,Explicit)
