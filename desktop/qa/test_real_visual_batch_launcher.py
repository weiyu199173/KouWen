"""Private launcher protocol tests only; no display, microphone, key or API."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from desktop.qa.real_visual_batch_launcher import (
    ChildMessages,NativeMutePipe,process_environment,safe_result,send_status)


class PrivateLauncherTest(unittest.TestCase):
    def test_only_native_mute_and_eof_signal_in_private_pipe(self):
        r,w=os.pipe()
        try:
            proxy=NativeMutePipe(w)
            self.assertIsNotNone(proxy.voice)
            proxy.mute_voice();self.assertEqual(os.read(r,1),b'M')
            proxy.close();self.assertEqual(os.read(r,1),b'')
            proxy.mute_voice()
        finally:os.close(r)

    def test_child_environment_excludes_user_desktop_provider_and_secret(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ,dict(
            DISPLAY=':999',XAUTHORITY='/bad',DEEPSEEK_API_KEY='fake-never-forward',
            DEEPSEEK_BASE_URL='https://invalid',NODE_OPTIONS='bad',LD_LIBRARY_PATH='/bad',
            HTTPS_PROXY='http://invalid',HOME='/bad',DBUS_SESSION_BUS_ADDRESS='bad')):
            home=Path(folder)
            env=process_environment(home)
            self.assertEqual(env['HOME'],str(home))
            self.assertEqual(env['TMPDIR'],str(home))
            for k in ('DISPLAY','XAUTHORITY','DEEPSEEK_API_KEY','DEEPSEEK_BASE_URL','NODE_OPTIONS',
                      'LD_LIBRARY_PATH','HTTPS_PROXY','DBUS_SESSION_BUS_ADDRESS'):
                self.assertNotIn(k,env)
            self.assertEqual((home/'run').stat().st_mode&0o777,0o700)

    def test_private_status_data_free_result_never_echoes_unknown_fields(self):
        counts=dict(model_decisions=2,files_attempted=2,messages_attempted=2,files_replies=2,messages_replies=2,
            input_attempted=True,input_submitted=True,retired=True,secret='not-a-real-key')
        r,w=os.pipe()
        try:
            send_status(w,dict(kind='result',counts=counts,terminal='user_verified',voice_confirmed=True,
                voice_release_known=True,key='never-output',owned_posts=1,owned_presses=1,owned_releases=1,owned_clicks=1))
            data=ChildMessages(r).receive(time.monotonic()+.3)
            result=safe_result(data)
            self.assertNotIn('never-output',json.dumps(result))
            self.assertNotIn('not-a-real-key',json.dumps(result))
            self.assertEqual(result['counts']['messages_attempted'],2)
            data['counts']['files_attempted']=3
            self.assertIsNone(safe_result(data))
        finally:os.close(r);os.close(w)

