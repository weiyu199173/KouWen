"""Exact two-turn local forecast QA. No real network or user/device permission.

The original DSH worker receives only a bounded, private loopback capability
for the current scope. The independently validated forecast, not arbitrary
model prose, is the authority for the final weather facts.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
import secrets
import threading
import time
from zoneinfo import ZoneInfo
from .weather_readback import forecast_weather, WeatherUnavailable

_ZONE=ZoneInfo('Asia/Shanghai')
_ALLOWED=(('beijing',3),('shanghai',1))
_CITY={'beijing':'北京','shanghai':'上海'}
_CURRENT_WORDS=re.compile(r'[\s，,。！？?!：:、]+')
_LEAD=r'(?:请|帮我|请帮我|我想|我想知道)?(?:查询|查一下|查查|查|查看|看看|看一下|告诉我)?'
_CHANGE=r'(?:改成|改为|改查|换成|换为|换查|那就|还是|就查|再查一下|请帮我|帮我)?'
_BEIJING=re.compile(_LEAD+r'(?:三天后北京|北京三天后|3天后北京|北京3天后)(?:的)?天气(?:预报|情况|怎么样|如何)?')
_SHANGHAI=re.compile(_CHANGE+_LEAD+r'(?:明天上海|上海明天)(?:的)?天气(?:预报|情况|怎么样|如何)?')


def forecast_intent(text, *, revised):
    """Small exact scope grammar; not a model/classifier or a source of facts.

    Both city and date must occur in the accepted full sentence. This is the
    whitelist for the exercise, not a general natural language weather parser.
    The actual DSH model must independently propose matching tool arguments.
    """
    if type(text) is not str or len(text)>100 or not text.strip():return None
    if any(ord(c)<32 for c in text):return None
    value=_CURRENT_WORDS.sub('',text)
    return (_ALLOWED[1] if _SHANGHAI.fullmatch(value) else None) if revised else (
        _ALLOWED[0] if _BEIJING.fullmatch(value) else None)


def _unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:raise ValueError('invalid forecast object')
        result[k]=v
    return result


@dataclass(eq=False,slots=True)
class _Ticket:
    scope:tuple
    request_id:str
    city:str
    day:int
    date:str
    token:str=field(repr=False)
    current:object=field(repr=False)
    deadline:float
    admitted:bool=False
    spent:bool=False
    retired:bool=False
    receipt:dict|None=field(default=None,repr=False)


class WeatherFixtureAccess:
    """Trusted explicit closed batch with only two fixed forecast requests.

    A caller supplies a local synthetic transport; this type cannot launch a
    real provider even if given a key. A new production grant is separate.
    """
    def __init__(self,transport,*,now=lambda:datetime.now(_ZONE)):
        if not callable(transport) or not callable(now):raise ValueError('explicit fixture transport required')
        self._transport,self._now=transport,now
        stamp=now()
        if not isinstance(stamp,datetime) or stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError('verified session calendar required')
        self.session_date=stamp.astimezone(_ZONE).date()
        self._lock=threading.Lock();self._thread_grant=threading.local()
        self._active=None;self._last_scope=None;self._bindings=0;self._reads=0;self._completed=0;self._closed=False
        access=self
        class Receiver(BaseHTTPRequestHandler):
            def setup(self):
                super().setup();self.connection.settimeout(2)
            def log_message(self,*_):pass
            def do_POST(self):
                try:
                    if (self.client_address[0]!='127.0.0.1' or self.path!='/weather' or
                        self.headers.get('Content-Type')!='application/json' or
                        len(self.headers.get_all('X-KouWen-Weather') or [])!=1 or
                        len(self.headers.get_all('Content-Length') or [])!=1 or
                        self.headers.get('Transfer-Encoding') is not None):
                        raise ValueError
                    declared=self.headers['Content-Length']
                    if not re.fullmatch(r'[0-9]{1,3}',declared):raise ValueError
                    count=int(declared)
                    if not 0<count<=256:raise ValueError
                    raw=self.rfile.read(count)
                    if len(raw)!=count:raise ValueError
                    body=json.loads(raw,object_pairs_hook=_unique)
                    value=access._lookup(self.headers['X-KouWen-Weather'],body)
                    raw=json.dumps(value,ensure_ascii=False,separators=(',',':')).encode()
                    self.send_response(200);self.send_header('Content-Type','application/json')
                    self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
                except Exception:
                    try:self.send_error(409,'weather unavailable')
                    except OSError:pass
        self._server=ThreadingHTTPServer(('127.0.0.1',0),Receiver)
        self._worker=threading.Thread(target=self._server.serve_forever,args=(.03,),daemon=True)
        self._worker.start()

    def counts(self):
        with self._lock:return dict(bound=self._bindings,reads=self._reads,completed=self._completed)

    def _live(self,ticket,*,admitted=True):
        with self._lock:
            if not self._local_live(ticket,admitted):return False
        try:current=ticket.current() is True
        except Exception:current=False
        with self._lock:return current and self._local_live(ticket,admitted)

    def _local_live(self,ticket,admitted=True):
        return (not self._closed and self._active is ticket and not ticket.retired and
                (not admitted or ticket.admitted) and time.monotonic()<ticket.deadline)

    def bind(self,text,scope,current,request_id):
        if not callable(current) or current() is not True or not isinstance(scope,tuple) or len(scope)!=2 or not isinstance(request_id,str) or not re.fullmatch('[a-f0-9]{24}',request_id):
            raise ValueError('exact current forecast turn required')
        with self._lock:
            prior=self._last_scope
            if self._closed or self._bindings>=2 or (prior is None and scope[1]!=1) or (
                prior is not None and (scope[0]!=prior[0] or scope[1]!=prior[1]+1)):
                raise ValueError('outside forecast batch')
            revised=prior is not None
            if self._active is not None and not self._active.retired:raise ValueError('prior forecast not retired')
            value=text
            if revised:
                if type(text) is not str or len(text)>2000:raise ValueError('invalid correction')
                data=json.loads(text,object_pairs_hook=_unique)
                if type(data) is not dict or set(data)!={'原始目标（仅供理解，不再执行）','当前有效目标'}:
                    raise ValueError('invalid correction')
                if forecast_intent(data['原始目标（仅供理解，不再执行）'],revised=False)!=_ALLOWED[0]:
                    raise ValueError('wrong original goal')
                value=data['当前有效目标']
            selected=forecast_intent(value,revised=revised)
            if selected!=_ALLOWED[self._bindings]:raise ValueError('outside forecast scope')
            city,day=selected
            ticket=_Ticket(scope,request_id,city,day,(self.session_date+timedelta(days=day)).isoformat(),
                           secrets.token_hex(32),current,time.monotonic()+30)
            self._bindings+=1;self._last_scope=scope;self._active=ticket
            self._thread_grant.ticket=ticket
            return ticket

    def launch_config(self):
        t=getattr(self._thread_grant,'ticket',None)
        with self._lock:
            if t is None or not self._local_live(t,False):raise ValueError('forecast grant retired')
            return dict(port=self._server.server_port,token=t.token,city=t.city,relativeDay=t.day,forecastDate=t.date)

    def admit(self,ticket):
        if not self._live(ticket,admitted=False):return False
        with self._lock:
            if not self._local_live(ticket,False) or ticket.admitted:return False
            ticket.admitted=True
            return True

    def _lookup(self,token,body):
        with self._lock:
            t=self._active
            if (t is None or not self._local_live(t) or type(token) is not str or
                not secrets.compare_digest(t.token,token) or t.spent or type(body) is not dict or
                set(body)!={'city','relativeDay'} or body['city']!=t.city or
                type(body['relativeDay']) is not int or body['relativeDay']!=t.day or self._reads>=2):
                raise ValueError('outside forecast scope')
            # Reserve before any possibly blocking I/O. Unknown delivery
            # consumes the attempt; no retry or quota return.
            t.spent=True;self._reads+=1
        if not self._live(t):raise ValueError('retired forecast')
        result=forecast_weather(t.city,t.day,session_date=self.session_date,current=lambda:self._live(t),
                                transport=self._transport,allow_network=False,now=self._now)
        if not self._live(t):raise ValueError('retired forecast')
        with self._lock:
            if not self._local_live(t) or result.get('source')!='fixture:open-meteo' or result.get('forecastDate')!=t.date:
                raise ValueError('unconfirmed forecast receipt')
            t.receipt=dict(result)
            return dict(result)

    def complete(self,ticket):
        # This is reached only after a complete actual SDK result plus
        # its own exact tool/stream accounting. Never use model-generated
        # city, date, temperature or weather text as data.
        if not self._live(ticket):raise ValueError('retired forecast')
        with self._lock:
            if not self._local_live(ticket) or not ticket.receipt or not ticket.spent:
                raise ValueError('no independently verified forecast receipt')
            receipt=dict(ticket.receipt);self._completed+=1
        if not self._live(ticket):raise ValueError('retired forecast')
        return (f"本机合成天气演练（非真实预报）：{receipt['cityLabel']} {receipt['forecastDate']}（北京时间），"
                f"最低 {receipt['minTemperatureC']:g} °C，最高 {receipt['maxTemperatureC']:g} °C，"
                f"WMO 天气代码 {receipt['weatherCode']}。来源：合成 Open-Meteo 格点日预报回执。")

    def revoke(self,scope=None,*,request_id=None):
        with self._lock:
            t=self._active
            if t is not None and (scope is None or t.scope==scope) and (request_id is None or t.request_id==request_id):t.retired=True;t.receipt=None

    def finish(self,ticket):
        with self._lock:ticket.retired=True;ticket.receipt=None
        if getattr(self._thread_grant,'ticket',None) is ticket:self._thread_grant.ticket=None

    def close(self):
        self.revoke()
        with self._lock:
            if self._closed:return
            self._closed=True
        self._server.shutdown();self._server.server_close();self._worker.join(2)
