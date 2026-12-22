import json
import unittest
from contextlib import closing
from http.client import HTTPConnection
from threading import Thread

from desktop.grounding.order_demo import match_demo
from desktop.host import Host, make_server


class OrderDemoTests(unittest.TestCase):
    payload = dict(layout=2, x=.5, y=.5, rows=[[1, 0, 0, 1, .5], [2, 0, .5, 1, 1]])

    def test_shared_edge_overlap_and_gap(self):
        self.assertEqual(match_demo(self.payload), {"layout": 2, "ids": [1, 2]})
        self.assertEqual(match_demo(dict(self.payload, rows=[[1, 0, 0, 1, .4]]))["ids"], [])
        self.assertEqual(match_demo(dict(self.payload, rows=[[1, 0, 0, 1, 1],
                                                             [2, .2, .2, .6, .6]]))["ids"], [1, 2])

    def test_malformed_snapshot_is_never_partially_accepted(self):
        row = self.payload["rows"][0]
        for change in (dict(x=True), dict(y=float("nan")), dict(layout=0),
                       dict(rows=[row, row]), dict(rows=[row, [2, 0, 0, 1, 0]]),
                       dict(rows=[[9, 0, 0, 1, 1]]), dict(kind="text"), dict(rows=[])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                match_demo(dict(self.payload, **change))

    def test_authenticated_read_only_route(self):
        for enabled in (False, True):
            host = Host(None, timeline=enabled)
            with make_server(host) as server:
                worker = Thread(target=server.serve_forever, daemon=True)
                worker.start()
                try:
                    def post(token, origin, body=json.dumps(self.payload)):
                        with closing(HTTPConnection(*server.server_address, timeout=2)) as conn:
                            conn.request("POST", "/api/order-demo", body, headers={
                                "X-Xukong-Key": token, "Origin": origin, "Content-Type": "application/json"})
                            r = conn.getresponse()
                            self.assertEqual(r.getheader("Cache-Control"), "no-store")
                            return r.status, json.loads(r.read())
                    self.assertEqual(post("", server.origin)[0], 404)
                    self.assertEqual(post(server.token, "https://example.invalid")[0], 404)
                    status, body = post(server.token, server.origin)
                    self.assertEqual(status, 200 if enabled else 404)
                    if enabled:
                        self.assertEqual(body, {"layout": 2, "ids": [1, 2]})
                        self.assertEqual(post(server.token, server.origin, '{"x":1,"x":2}')[0], 400)
                        self.assertFalse(host.timeline.snapshot()["events"])
                    self.assertIsNone(host.task)
                finally:
                    server.shutdown()
                    worker.join(2)
