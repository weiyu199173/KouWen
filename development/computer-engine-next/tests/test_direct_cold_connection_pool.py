"""Prepared original HTTP pool; no internet and no actual credential or device."""
import unittest,asyncio
from unittest.mock import patch
import httpx
from freefall.providers import _http
from computer_engine.runtime.direct_first_provider import BASE_URL


class ColdPool(unittest.IsolatedAsyncioTestCase):
    async def test_cold_head_only_same_pool_without_credentials(self):
        seen=[]
        async def respond(req):
            seen.append((req.method,str(req.url),await req.aread(),req.headers.get("authorization")))
            return httpx.Response(200,content=b"")
        actual_cls=httpx.AsyncClient
        async with actual_cls(transport=httpx.MockTransport(respond)) as c:
            with patch.dict(_http._clients,{},clear=True),patch.object(_http.httpx,"AsyncClient",return_value=c) as constructor:
                self.assertFalse(await _http.warm_if_no_direct_pool("https://other.invalid"))
                self.assertTrue(await _http.warm_if_no_direct_pool(BASE_URL))
                self.assertIs(_http.client(BASE_URL),c)
                self.assertFalse(await _http.warm_if_no_direct_pool(BASE_URL))
                await _http.client(BASE_URL).post(BASE_URL+"/chat/completions",content=b"synthetic",headers={"authorization":"Bearer synthetic"})
                self.assertFalse(await _http.warm_if_no_direct_pool(BASE_URL))
                self.assertEqual(constructor.call_count,1)
                self.assertEqual(seen,[("HEAD",BASE_URL+"/",b"",None),
                                       ("POST",BASE_URL+"/chat/completions",b"synthetic","Bearer synthetic")])
