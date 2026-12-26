"""The original paired Host's private HTTP reminder lane, real SQLite only."""
from datetime import datetime, timedelta, timezone
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest

from desktop.assistant import Assistant
from desktop.assistant.official_desktop_link import OfficialDesktopLink
from desktop.host import make_server
from desktop.qa.native_official_companion_text import CompanionHost


class Clocked(Assistant):
    # Fixed fictional time only; the original DB operations stay real.
    clock=datetime(2026,12,26,12,tzinfo=timezone.utc)

    def due(self, now=None, **options):
        return super().due(self.clock if now is None else now,**options)

    def ack_due_reminder(self,rid,at,*,now=None):
        return super().ack_due_reminder(rid,at,now=self.clock if now is None else now)

    def snooze_due_reminder(self,rid,at,*,now=None):
        return super().snooze_due_reminder(rid,at,now=self.clock if now is None else now)


class PairedReminderAck(unittest.TestCase):
    def test_actual_existing_paired_http_dismiss_receipt_and_snooze_cas(self):
        with TemporaryDirectory() as directory:
            root=Path(directory);pair=root/"pair";pair.mkdir(mode=0o700)
            profile=Clocked(root/"state.sqlite3")
            at=int(profile.clock.timestamp())
            with profile._db() as db:
                for i,body in enumerate(("虚构提醒一","虚构提醒二")):
                    db.execute("INSERT INTO reminders(at,body) VALUES(?,?)",(at-2+i,body))
            # The exact original link shape chooses the formal plain text
            # Host mode, but has no real process or credential/provider.
            link=OfficialDesktopLink(pair,"a"*64,object())
            host=CompanionHost(profile,dsh=link,dsh_text_only=True,plain_keyboard=True)
            with make_server(host) as server:
                worker=Thread(target=server.serve_forever,daemon=True);worker.start()
                self.assertEqual(server.server_address[0],"127.0.0.1")
                def request(path="/api/state",payload=None,authorized=True):
                    conn=HTTPConnection("127.0.0.1",server.server_port,timeout=3)
                    headers={"X-Xukong-Key":server.token if authorized else "incorrect",
                             "Origin":server.origin,"Content-Type":"application/json"}
                    try:
                        conn.request("GET" if payload is None else "POST",path,
                                     None if payload is None else json.dumps(payload),headers)
                        reply=conn.getresponse()
                        return reply.status,json.loads(reply.read())
                    finally:conn.close()
                def state():
                    code,value=request()
                    self.assertEqual(code,200)
                    self.assertTrue(value["dshTextOnly"])
                    self.assertEqual(value["dshTextReceiver"],"deepseek")
                    self.assertTrue(value["officialTextPreview"]["available"])
                    return value["reminder"]
                def command(kind,row):
                    return dict(kind=kind,reminderId=row["id"],displayedAt=row["at"])
                try:
                    a=state()
                    self.assertEqual(a,{"id":1,"at":at-2,"text":"虚构提醒一"})
                    dismiss=command("ack_reminder",a)
                    self.assertEqual(request("/api/command",dismiss,False)[0],404)
                    self.assertEqual(state(),a)
                    self.assertEqual(request("/api/command",dismiss),(200,{"ok":True}))
                    b=state()
                    self.assertEqual(b,{"id":2,"at":at-1,"text":"虚构提醒二"})
                    self.assertEqual(request("/api/command",dismiss),(409,{"ok":False}))
                    self.assertEqual(state(),b)
                    # Explicit snooze on second row uses the existing
                    # separate receipt. Late ack of old occurrence rejects.
                    snooze=command("snooze_due_reminder",b)
                    self.assertEqual(request("/api/command",snooze),
                        (200,{"ok":True,"snooze":{"id":2,"at":at+300,"previousAt":at-1}}))
                    self.assertEqual(request("/api/command",command("ack_reminder",b)),(409,{"ok":False}))
                    self.assertIsNone(state())
                    profile.clock+=timedelta(minutes=5)
                    new=state()
                    self.assertEqual(new,{"id":2,"at":at+300,"text":"虚构提醒二"})
                    self.assertEqual(request("/api/command",command("ack_reminder",b)),(409,{"ok":False}))
                    self.assertEqual(state(),new)
                    self.assertEqual(request("/api/command",command("ack_reminder",new)),(200,{"ok":True}))
                    self.assertIsNone(state())
                    with profile._db() as db:self.assertEqual(db.execute("SELECT count(*) FROM reminders").fetchone(),(0,))
                    self.assertFalse(link.used)
                    self.assertEqual(link.model_posts,0)
                    self.assertIsNone(host._dsh_task)
                    self.assertIsNone(host._continuous_voice)
                finally:
                    host.begin_shutdown();server.shutdown();worker.join(4)
                self.assertFalse(worker.is_alive())


if __name__=="__main__":unittest.main()
