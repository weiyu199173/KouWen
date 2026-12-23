"""Explicit one-shot native visual QA, no model, real media or system execution.

This test-only program uses the exact normal Host HTTP + native shell but
synthetic state rows from a temporary test profile. All commands are denied;
no fixture argument is accepted by ordinary desktop.host.
"""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic

from desktop.assistant import Assistant
from desktop.host import Host, Handler, make_server, serve_native
from desktop.native.linux_overlay import prepare_startup


class SyntheticBriefHost(Host):
    def __init__(self, assistant, mode, clock=monotonic):
        super().__init__(assistant)
        self.mode=mode
        self.clock=clock
        self.started=clock()
        self.command_count=0

    def snapshot(self):
        s=super().snapshot()
        elapsed=self.clock()-self.started
        if self.mode=='transient':
            if elapsed>=2:
                t={'taskId':'a'*32,'revision':1,'paused':False}
                s.update(dshTask=t, dshPreview={'taskId':t['taskId'],'revision':1,'status':'ready'})
        elif self.mode=='stream':
            # Five successive transient observations, with arrivals much
            # faster than an 8s life. The second/third must follow the first
            # through the same birthplace before its own complete exit.
            if elapsed>=5:
                index=min(4,int((elapsed-5)//.9))
                task_id=str(index+1)*32
                t={'taskId':task_id,'revision':1,'paused':False}
                s.update(dshTask=t,dshPreview={'taskId':task_id,'revision':1,'status':'ready'})
        elif self.mode=='pressure':
            # Separate synthetic states spaced far enough apart for the real
            # Host polling path. A fixed card among live transients is never
            # displaced; later fourth/fifth states apply queue pressure.
            if elapsed>=5:
                index=min(4,int((elapsed-5)//.9))
                task_id=str(index+1)*32
                t={'taskId':task_id,'revision':1,'paused':index in (1,4)}
                s.update(dshTask=t,dshPreview={'taskId':task_id,'revision':1,
                         'status':'cancelled' if t['paused'] else 'ready'})
        elif elapsed>=2:
            # Four separate fixed synthetic states, newest remains current.
            index=min(3,int((elapsed-2)//2))
            t={'taskId':str(index+1)*32,'revision':1,'paused':index!=3}
            s.update(dshTask=t,dshPreview={'taskId':t['taskId'],'revision':1,
                     'status':'cancelled' if index!=3 else 'awaiting_permissions'})
        return s

    def command(self,payload):
        raise AssertionError('test-only read view may never dispatch')


class ReadOnlyFixtureHandler(Handler):
    # Reject even special preview/scope endpoints before any normal Handler
    # dispatch, and count actual HTTP requests instead of the model UI calls.
    def do_POST(self):
        self.server.core.command_count+=1
        return self.reply(409,{"ok":False})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=('fixed','transient','pressure','stream'),default='fixed')
    args=p.parse_args()
    runner=prepare_startup()
    with TemporaryDirectory(prefix='kouwen-native-brief-fixture-') as tmp:
        host=SyntheticBriefHost(Assistant(Path(tmp)/'fiction.sqlite3'),args.mode)
        with make_server(host) as server:
            server.RequestHandlerClass=ReadOnlyFixtureHandler
            print('仅原生合成状态校验；所有真实命令均拒绝。使用实际窗口交互检查，右键退出。',flush=True)
            serve_native(server,runner)
        print(json.dumps({'synthetic':True,'commands_refused':host.command_count,'model':0,
                          'screen':0,'physical_input_executor':0},ensure_ascii=False))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
