"""Host ceilings and the fixed service route. All traffic terminates locally."""
from http.client import HTTPConnection
from unittest import TestCase, mock

from desktop.dsh_visual import test_pet_scope as fixture
from desktop.dsh_visual.pet_scope import Platform, ScopeAccess
from desktop.dsh_visual.scope_relay import DeepSeekReceiver


class AccessTests(TestCase):
    setup_app = fixture.PetScope.setup_app
    setUp = fixture.PetScope.setUp
    bind = fixture.PetScope.bind
    call = fixture.PetScope.call
    prepared = fixture.PetScope.prepared
    wait = fixture.PetScope.wait
    watching = fixture.PetScope.watching
    wait_for_terminal = fixture.PetScope.wait_for_terminal
    counters = fixture.PetScope.counters
    modes = frozenset({'local', 'send'})

    def test_host_ceiling_blocks_input_even_with_receiver(self):
        self.bind()
        self.assertEqual(self.host.snapshot()['dshPreview']['scopeModes'], ['local', 'send'])
        for mode in ('input', None, {}, True):
            self.assertIsNone(self.call('dsh_scope_prepare', mode=mode))
        token = self.prepared('send')
        self.assertIsNone(self.call('dsh_scope_grant', scopeId=token, mode='input'))
        self.assertEqual(self.counters(), (0, 0, 0))

    def test_no_implicit_provider_or_endpoint(self):
        for modes in ({'local'}, frozenset({'input'}), frozenset({'send'}), frozenset({'all'})):
            with self.assertRaises(ValueError):
                ScopeAccess(Platform(), modes)
        for key in (None, '', 'line\nbreak'):
            with self.assertRaises(ValueError):
                DeepSeekReceiver(key)

    def test_revision_retires_the_original_offer(self):
        self.bind()
        old = self.prepared('local')
        self.assertTrue(self.host.command(dict(kind='dsh_revise', text='虚构修订', **{
            k: self.ids[k] for k in ('taskId', 'revision')})))
        self.assertIsNone(self.call('dsh_scope_grant', scopeId=old))
        self.assertEqual(self.counters(), (0, 0, 0))

    def test_local_association_alone_cannot_retrieve_private_scope(self):
        self.bind()
        token = self.prepared('local')
        brief = self.call('dsh_scope_read')['permissionScope']
        self.assertEqual(brief['phase'], 'offered')
        self.assertNotIn('scopeId', brief)
        self.assertNotIn('goal', brief)
        self.assertNotIn('target', brief)
        self.assertIsNone(self.call('dsh_scope_read', scopeId='0' * 32))
        self.assertEqual(self.call('dsh_scope_read', scopeId=token)['permissionScope']['scopeId'], token)

    def test_host_stop_retires_private_scope(self):
        self.bind()
        token = self.prepared('local')
        attempt = self.host._pet_preview.attempt
        self.assertTrue(self.host.stop_current())
        self.assertTrue(attempt.stop.is_set())
        self.assertTrue(attempt.scope.stop.is_set())
        self.assertIsNone(self.call('dsh_scope_grant', scopeId=token))
        self.assertEqual(self.counters(), (0, 0, 0))

    def service(self, status, *, cancel_at_connect=False):
        # Intercept the TLS constructor before injecting a synthetic credential.
        # The original relay, SDK and HTTP parsers run without any DNS lookup.
        calls = []
        test = self
        self.api.file_status = status
        class LocalWire(HTTPConnection):
            def connect(self):
                super().connect()
                if cancel_at_connect:
                    test.call('dsh_preview_cancel')

            def request(self, method, path, body=None, headers=None):
                calls.append((method, path, headers['x-api-key']))
                super().request(method, path.removeprefix('/anthropic'), body, headers)

        with mock.patch('desktop.dsh_visual.scope_relay.HTTPSConnection',
                        side_effect=lambda *a, **kw: LocalWire('127.0.0.1', self.api.server_port, timeout=3)) as tls:
            key = 'fictional-receiver-only'
            receiver = DeepSeekReceiver(key)
            self.assertNotIn(key, repr(receiver))
            self.host._pet_preview._platform.destination = receiver
            self.bind()
            token = self.prepared('send')
            detail = self.call('dsh_scope_read', scopeId=token)['permissionScope']
            self.assertEqual(detail['routePaths'], ['/anthropic/v1/files','/anthropic/v1/messages'])
            self.assertIn('https://api.deepseek.com', detail['recipient'])
            self.assertNotIn(key, str(detail) + str(self.host.snapshot()))
            tls.assert_not_called()
            self.watching()
            self.assertEqual(self.call('dsh_scope_grant', scopeId=token), {})
            if cancel_at_connect:
                self.wait(lambda: self.host._pet_preview.attempt.stop.is_set())
                self.wait(lambda: tls.call_count == 1)
                self.assertEqual(calls, [])
                self.assertEqual(self.api.seen, [])
            else:
                self.wait_for_terminal('finished', 'unavailable')
                paths = detail['routePaths'] if status in (200, 404) else detail['routePaths'][:1]
                self.assertEqual(calls, [('POST', path, key) for path in paths])
                self.assertEqual(len(self.api.calls), int(status in (200, 404)))
                if self.api.calls:
                    self.assertNotIn(key, str(self.api.calls))
                    self.assertEqual(self.api.calls[0]['max_tokens'],1024)
                    self.assertEqual(self.api.calls[0]['thinking'],{'type':'disabled'})
                    self.assertEqual(self.api.calls[0].get('tools',[]),[])
                    source = self.api.calls[0]['messages'][0]['content'][-1]['source']
                    self.assertEqual(source['type'], 'file' if status == 200 else 'base64')
            for call in tls.call_args_list:
                self.assertEqual(call.args, ('api.deepseek.com', 443))
            self.io.send.assert_not_called()

    def test_fixed_service_reference(self):
        self.service(200)

    def test_fixed_service_same_image_fallback(self):
        self.service(404)

    def test_redirect_never_follows_or_sends_messages(self):
        self.service(307)

    def test_cancel_between_connect_and_write(self):
        self.service(200, cancel_at_connect=True)


class Provisioning(TestCase):
    def test_only_injected_native_dsh_gets_modes(self):
        import os
        import sys
        from tempfile import TemporaryDirectory
        from desktop import host

        seen = []

        def runner(server):
            seen.append(server.core._pet_preview.modes)

        for access in (None, ScopeAccess(Platform())):
            with TemporaryDirectory() as folder, \
                    mock.patch.object(sys, 'argv', ['desktop.host', '--native', '--dsh', '--profile', folder]), \
                    mock.patch.dict(os.environ, {'DEEPSEEK_API_KEY': 'offline-fixture'}), \
                    mock.patch.object(host, '_prepare_native', return_value=runner):
                host.main(scope_access=access)
        self.assertEqual(seen, [frozenset(), frozenset({'local'})])

    def test_other_entries_reject_injection(self):
        import sys
        from desktop import host
        for flags in ('--visual', '--native', '--dsh', '--native --dsh --print-local-url',
                      '--native --dsh --timeline', '--native --dsh --vision-pixel-review'):
            with self.subTest(flags=flags), mock.patch.object(sys, 'argv', ['desktop.host', *flags.split()]), \
                    mock.patch.object(sys, 'stderr'), self.assertRaises(SystemExit):
                host.main(scope_access=ScopeAccess(Platform()))
