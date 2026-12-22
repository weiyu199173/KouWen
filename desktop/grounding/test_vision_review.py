"""Production Host/HTTP handler with in-process streams; no listening socket."""
from base64 import b64decode
from io import BytesIO
from json import dumps, loads
import socket
from struct import unpack
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zlib import decompress

from desktop.grounding.vision_review import VisionProvider
from desktop.host import Handler, Host


class _Connection:
    def __init__(self, request):
        self.incoming = BytesIO(request)
        self.outgoing = bytearray()

    def makefile(self, *_args):
        return self.incoming

    def sendall(self, data):
        self.outgoing.extend(data)

    def settimeout(self, _seconds):
        pass


class _Assistant:
    due = staticmethod(lambda: [])
    def chat(self, *_args, **_kwargs):
        raise AssertionError("vision must not fall back to text")


def _handle(host, *, post=None, auth=True, origin=True):
    body = post if type(post) is bytes else dumps(post).encode()
    endpoint = "/api/state" if post is None else "/api/command"
    request = (f'{"GET" if post is None else "POST"} {endpoint} HTTP/1.1\r\n'
        'Host: 127.0.0.1:41000\r\n'
        f'Origin: {"http://127.0.0.1:41000" if origin else "http://127.0.0.1:41001"}\r\n'
        f'X-Xukong-Key: {"fake-session-token" if auth else "denied"}\r\n'
        f'Content-Type: application/json\r\nContent-Length: {len(body)}\r\n'
        'Connection: close\r\n\r\n').encode() + body
    transport = _Connection(request)
    Handler(transport, ("127.0.0.1", 55555),
            SimpleNamespace(core=host, origin="http://127.0.0.1:41000", token="fake-session-token"))
    headers, response = bytes(transport.outgoing).split(b"\r\n\r\n",1)
    return int(headers.split()[1]), loads(response)


def _post(core, kind, status=200, **fields):
    code, msg = _handle(core, post=dict(kind=kind, **fields))
    if code != status or msg != {"ok": status==200}:
        raise AssertionError((code,msg))
    return msg


def _state(core):
    code, result = _handle(core)
    if code != 200:
        raise AssertionError(code)
    return result


def _offer(core, sample):
    _post(core, "vision_prepare", sample=sample)
    return _state(core)["visionReview"]


def _match_wire(body):
    msg = loads(body)
    assert set(msg) == {"role","content"} and msg["role"]=="user"
    text, image = msg["content"]
    assert set(text)=={"type","text"} and text["type"]=="text"
    assert set(image)=={"type","image_url"} and image["type"]=="image_url"
    png = b64decode(image["image_url"]["url"].split(",")[1],validate=True)
    # A/B substitute derives state only from the exact pixel stream, not from
    # sample labels, expected outcomes, or supplied fixture identifiers.
    offset=8
    parts=[]
    while offset<len(png):
        size=unpack(">I",png[offset:offset+4])[0]
        if png[offset+4:offset+8]==b"IDAT":
            parts.append(png[offset+8:offset+8+size])
        offset+=size+12
    rgb=decompress(b"".join(parts))
    def pixel(x):
        i=56*(320*3+1)+1+x*3
        return tuple(rgb[i:i+3])
    marked=[name for name,x in (("left",86),("right",234)) if pixel(x)==(255,197,44)]
    prediction=(dict(kind="candidate",candidate=marked[0],reason="visible") if len(marked)==1
                else dict(kind="wait",candidate=None,reason="not_visible"))
    return dumps(prediction).encode(), text["text"], image["image_url"]["url"]


class VisionHostTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(patch.stopall)
        patch.object(socket, "socket", side_effect=AssertionError("network disabled")).start()
        self.sent=[]
        self.calls=[]
        def executor(*args):
            self.calls.append(args)
            raise AssertionError("no execution permitted")
        self.executor=executor

    def _host(self, provider=None):
        return Host(_Assistant(), executor=self.executor, vision_provider=provider)

    def _provider(self, take, _deadline):
        body=take()
        if body is None:
            return None
        self.assertIsNone(take(), "grant must be one-shot")
        reply,text,image=_match_wire(body)
        self.sent.append((text,image))
        return reply

    def _with(self, responder=None):
        return self._host(VisionProvider("进程内测试替身", responder or self._provider))

    def _join(self, host):
        with host.lock:
            worker=host._vision._worker
        if worker is not None:
            worker.join(2)
            self.assertFalse(worker.is_alive())

    def test_default_disabled_no_anonymous_approval_or_raw_input(self):
        core=self._host()
        self.assertNotIn("visionReview",_state(core))
        _post(core,"vision_prepare",409,sample="left")
        core=self._with()
        self.assertEqual(_handle(core,post={"kind":"vision_prepare","sample":"left"},origin=False)[0],404)
        self.assertEqual(_handle(core,post={"kind":"vision_prepare","sample":"left"},auth=False)[0],404)
        self.assertEqual(_handle(core,post=b'{"kind":"vision_prepare","sample":"left","sample":"right"}')[0],400)
        _post(core,"vision_prepare",409,sample="left",frame="fake raw screenshot")
        _post(core,"vision_prepare",409,sample="native-screenshot")
        shown=_offer(core,"left")
        _post(core,"vision_confirm",409,offerId=shown["offerId"],text="private voice text")
        self.assertFalse(self.sent)

    def test_same_text_pixel_only_ab_and_missing_frame_route(self):
        core=self._with()
        for sample,decision in (("left",{"kind":"candidate","candidate":"left","reason":"visible"}),
                                ("right",{"kind":"candidate","candidate":"right","reason":"visible"}),
                                ("empty",{"kind":"wait","candidate":None,"reason":"not_visible"})):
            shown=_offer(core,sample)
            self.assertEqual(shown["status"],"review")
            self.assertEqual(shown["destination"],"进程内测试替身")
            self.assertEqual(len(self.sent), ("left","right","empty").index(sample))
            _post(core,"vision_confirm",offerId=shown["offerId"])
            self._join(core)
            state=_state(core)
            result=state["visionReview"]
            self.assertEqual(result["status"],"result")
            self.assertEqual(result["decision"],decision)
            self.assertNotIn("png",result)
            self.assertNotIn("prompt",result)
            self.assertEqual(self.sent[-1],(shown["prompt"],shown["png"]))
            self.assertEqual(state["phase"],"idle")
            self.assertIsNone(state["taskId"])
            self.assertIsNone(state["receipt"])
        self.assertEqual(len(self.sent),3)
        self.assertEqual(len({x[0] for x in self.sent}),1)
        self.assertEqual(len({x[1] for x in self.sent}),3)
        self.assertFalse(self.calls)

    def test_stale_confirmation_and_repeated_gesture_never_send(self):
        core=self._with()
        stale=_offer(core,"left")
        selected=_offer(core,"right")
        _post(core,"vision_confirm",409,offerId=stale["offerId"])
        _post(core,"vision_withdraw",409,offerId=stale["offerId"])
        self.assertFalse(self.sent)
        _post(core,"vision_confirm",offerId=selected["offerId"])
        _post(core,"vision_confirm",409,offerId=selected["offerId"])
        self._join(core)
        self.assertEqual(len(self.sent),1)

    def test_stop_before_take_blocks_output_and_same_host_slot(self):
        entered, release=Event(),Event()
        def response(take, deadline):
            entered.set()
            release.wait(2)
            return self._provider(take,deadline)
        core=self._with(response)
        approval=_offer(core,"left")
        _post(core,"vision_confirm",offerId=approval["offerId"])
        try:
            self.assertTrue(entered.wait(1))
            _post(core,"stop")
            _post(core,"vision_prepare",409,sample="right")
            _post(core,"text",409,text="计算 2+2")
            self.assertEqual(_state(core)["visionReview"]["status"],"withdrawn_unsent")
        finally:
            release.set()
            self._join(core)
        self.assertFalse(self.sent)
        self.assertFalse(_state(core)["visionReview"]["busy"])

    def test_local_withdraw_after_take_no_late_result_and_no_overlap(self):
        entered, release=Event(),Event()
        def response(take, deadline):
            result=self._provider(take,deadline)
            entered.set()
            release.wait(2)
            return result
        core=self._with(response)
        approval=_offer(core,"left")
        _post(core,"vision_confirm",offerId=approval["offerId"])
        try:
            self.assertTrue(entered.wait(1))
            _post(core,"vision_withdraw",offerId=approval["offerId"])
            self.assertEqual(_state(core)["visionReview"]["status"],"withdrawn_unknown")
            _post(core,"vision_prepare",409,sample="right")
            _post(core,"text",409,text="Hermes 涉及其他任务")
            self.assertTrue(_state(core)["visionReview"]["busy"])
        finally:
            release.set()
            self._join(core)
        state=_state(core)["visionReview"]
        self.assertNotIn("decision",state)
        self.assertFalse(state["busy"])
        self.assertEqual(len(self.sent),1)
        _offer(core,"right")

    def test_new_host_turn_must_review_again_and_shutdown_hides_result(self):
        core=self._with()
        approval=_offer(core,"left")
        code, receipt=_handle(core,post={"kind":"text","text":"计算 2+2"})
        self.assertEqual(code,200)
        self.assertTrue(receipt["ok"])
        self.assertIn("reviewTaskId",receipt)
        _post(core,"vision_confirm",409,offerId=approval["offerId"])
        local=_state(core)
        self.assertEqual(local["phase"],"awaiting_approval")
        _post(core,"deny",taskId=local["taskId"])
        next_approval=_offer(core,"left")
        _post(core,"vision_confirm",offerId=next_approval["offerId"])
        self._join(core)
        core.begin_shutdown()
        self.assertNotIn("visionReview",_state(core))
        _post(core,"vision_prepare",409,sample="left")
        self.assertFalse(self.calls)

    def test_no_malformed_response_or_message_replay(self):
        def malformed(take, deadline):
            self._provider(take,deadline)
            return b'{"kind":"tool","candidate":"left","reason":"visible"}'
        core=self._with(malformed)
        shown=_offer(core,"left")
        _post(core,"vision_confirm",offerId=shown["offerId"])
        self._join(core)
        view=_state(core)["visionReview"]
        self.assertEqual(view["status"],"unknown")
        self.assertNotIn("decision",view)
        self.assertFalse(self.calls)
        _post(core,"vision_confirm",409,offerId=shown["offerId"])
        self.assertEqual(len(self.sent),1)

    def test_adapter_without_taking_cannot_publish_and_next_explicit_request_works(self):
        core=self._with(lambda take, deadline:b'{"kind":"candidate","candidate":"right","reason":"visible"}')
        approval=_offer(core,"left")
        _post(core,"vision_confirm",offerId=approval["offerId"])
        self._join(core)
        view=_state(core)["visionReview"]
        self.assertEqual(view["status"],"not_sent")
        self.assertNotIn("decision",view)
        _offer(core,"right")
