import asyncio,ctypes,os,re,subprocess,time,http.server,threading,json,hmac,hashlib,secrets
from websockets.asyncio.server import serve
assert os.environ['DISPLAY']==':154' and os.environ.get('KOUWEN_ACTUAL_SCOPE_FIXTURE')=='isolated'
BINARY=os.environ['KOUWEN_OWNER_FIXTURE_BIN']
# New synthetic blank Edge only. This is fixture setup, not product focus.
raw=subprocess.check_output(['xwininfo','-root','-tree'],text=True)
candidates=[]
for line in raw.splitlines():
 m=re.search(r'^\s*(0x[\da-f]+).*?(\d+)x(\d+)\+',line)
 if m and int(m[2])>400 and int(m[3])>200 and int(m[2])<1440:
  if 'Map State: IsViewable' in subprocess.check_output(['xwininfo','-id',m[1]],text=True):
   candidates.append((int(m[2])*int(m[3]),int(m[1],16)))
assert candidates, 'synthetic browser viewable window missing'
win=max(candidates)[1]
x=ctypes.CDLL('libX11.so.6');x.XOpenDisplay.restype=ctypes.c_void_p;d=x.XOpenDisplay(None);assert d
x.XSetInputFocus(ctypes.c_void_p(d),ctypes.c_ulong(win),1,0);x.XSync(ctypes.c_void_p(d),0);time.sleep(.2)
xt=ctypes.CDLL('libXtst.so.6');xt.XTestFakeMotionEvent(ctypes.c_void_p(d),0,477,70,0)
xt.XTestFakeButtonEvent(ctypes.c_void_p(d),1,1,0);xt.XTestFakeButtonEvent(ctypes.c_void_p(d),1,0,0);x.XFlush(ctypes.c_void_p(d));time.sleep(.5)
reached=threading.Event()
class Handler(http.server.BaseHTTPRequestHandler):
 def do_GET(self):
  if self.path=='/kouwen-fixture':reached.set()
  self.send_response(200);self.end_headers();self.wfile.write(b'<p>synthetic fixture</p>')
 def log_message(self,*_):pass
srv=http.server.HTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=srv.serve_forever,daemon=True).start()
URL=f'http://127.0.0.1:{srv.server_port}/kouwen-fixture'
TOKEN=secrets.token_hex(32)
REC={'provider':'deepseek-direct','provider_name':'deepseek:deepseek-flash','endpoint':'https://api.deepseek.com/chat/completions','configuration':'0af210d5c57c5ecff42fe5c5cc3bf9eb48040623351d58cda654de17479c44f3','owner_generation':2}
SESSION='synthetic-state-fixture'
choices=json.loads(subprocess.check_output([BINARY,'--list-owner-displays'],text=True))['displays']
choice=next(x for x in choices if x['id']==2147483647)
assert (choice['width_pt'],choice['height_pt'],choice['origin'])==(1440.0,900.0,[0.0,0.0])
REVIEW={'receiver':REC,'scope_revision':8,'screen':'selected-display','input':'selected-display','target_signature':choice['target_signature'],'action_profile':'c3-goal-v2-nav'}
def proof(role,nonce):return hmac.new(TOKEN.encode(),f'freefall owner {role}\n{nonce}'.encode(),hashlib.sha256).hexdigest()
def envmsg(kind,data):return json.dumps({'type':kind,'id':'synthetic-evt','session':SESSION,'ts':time.time(),'data':data})
async def main():
 done=asyncio.get_running_loop().create_future()
 async def handler(ws):
  print('Fixture WS connected',flush=True)
  try:
   async def recv(want):
    while True:
     packet=await asyncio.wait_for(ws.recv(),8)
     if not isinstance(packet,str):continue # do not store or inspect synthetic JPEG
     msg=json.loads(packet)
     print('fixture ws event',msg['type'],flush=True)
     if msg['type']==want:return msg['data']
   async def send(k,v):await ws.send(envmsg(k,v))
   create=await recv('session.create')
   assert create['owner_proof']==proof('app',create['owner_nonce'])
   caps=create['capabilities'];assert 'kouwen.c3.desktop-keyboard.v1' in caps and 'kouwen.c3.pointer.v1' in caps
   assert 'kouwen.c2.focus.v1' not in caps and 'kouwen.c3.document.v1' not in caps
   await send('session.created',{'session':SESSION,'brain':'synthetic-fixture','owner_proof':proof('brain',create['owner_nonce']),'provider':'deepseek:deepseek-flash','decider':'local','stt':'off','kouwen_direct_receiver':REC,'kouwen_direct_no_screen':False})
   state=await recv('client.state')
   assert state['held']==[] and state['pointer']=={'x':477.0,'y':70.0},state
   assert state.get('frontmost_app') is None and 'ax_focus' not in state
   print('Actual authenticated C3-only owner startup held-empty and root pointer published (no focus capability)',flush=True)
   # Check repeated actual idle producer, not only initial startup report.
   state=await recv('client.state');assert state['held']==[] and state['pointer']=={'x':477.0,'y':70.0}
   print('Actual C3-only idle held-empty state republished',flush=True)
   await send('task.updated',{'task_id':4,'state':'active','title':'synthetic-fixture'})
   last_seq=0
   for i,line in enumerate(['press control+l','type '+URL,'press return'],1):
    while True:
     frame=await recv('media.frame.meta')
     if frame['seq']>last_seq and frame.get('kouwen_geometry'):break
    seq=frame['seq'];last_seq=seq
    assert all(k not in frame for k in ('kouwen_key_nav','kouwen_focus','kouwen_document_focus')),list(frame)
    await send('computer.commands',{'cmds':[{'cmd_id':f'fixture-{i}','line':line,'seq':seq,'frame_seq':seq,'mode':'drive'}]})
    state=await recv('client.state');assert state['held']==[],state
    data=await recv('computer.command.results');r=data['results'][0];assert r['ok'] is True,(i,r.get('error'),r.get('reason'))
    assert r['cmd_id']==f'fixture-{i}'
    if i==2:
     r=r['observed']['kouwen_c3_window_type'];assert r['char_count']==len(URL) and r['release_known'] is True
     print(f'Original native queue actual type ACK count={len(URL)} held-empty release_known=true',flush=True)
    else:
     r=r['observed']['kouwen_c3_key_nav'];assert r['release_known'] is True
     print(f'Original native queue actual key ACK pairs={r["key_pairs"]} held-empty release_known=true',flush=True)
   assert await asyncio.to_thread(reached.wait,10),'localhost fixture navigation not observed'
   print('Independent synthetic localhost HTTP navigation verified',flush=True)
   # Deliberate fixture-only window switch after actual browser navigation;
   # product queue performs no AX read/check and only receives normal OS keys.
   entry=await asyncio.create_subprocess_exec('/usr/bin/python3','-B','entry.py',stderr=open('gtk-fixture.log','w'))
   try:
    await asyncio.sleep(2)
    assert entry.returncode is None, 'synthetic GTK fixture exited before input'
    raw=subprocess.check_output(['xwininfo','-root','-tree'],text=True)
    target=next(int(m[1],16) for row in raw.splitlines() if (m:=re.search(r'^\s*(0x[\da-f]+) "scope fixture entry"',row)))
    x.XSetInputFocus(ctypes.c_void_p(d),ctypes.c_ulong(target),1,0);x.XSync(ctypes.c_void_p(d),0)
    for i,line in enumerate(['type synthetic scope hello','press return'],4):
     while True:
      frame=await recv('media.frame.meta')
      if frame['seq']>last_seq and frame.get('kouwen_geometry'):break
     seq=frame['seq'];last_seq=seq
     assert all(k not in frame for k in ('kouwen_key_nav','kouwen_focus','kouwen_document_focus'))
     await send('computer.commands',{'cmds':[{'cmd_id':f'fixture-{i}','line':line,'seq':seq,'frame_seq':seq,'mode':'drive'}]})
     state=await recv('client.state');assert state['held']==[]
     data=await recv('computer.command.results');r=data['results'][0];assert r['ok'] is True,(i,r.get('error'))
     receipt=r['observed']['kouwen_c3_window_type' if i==4 else 'kouwen_c3_key_nav'];assert receipt['release_known'] is True
     print('Second independent actual GTK window native receipt',i,receipt.get('char_count',receipt.get('key_pairs')),flush=True)
    for _ in range(30):
     if os.path.exists('entry-receipt'):break
     await asyncio.sleep(.1)
    assert open('entry-receipt').read()==str(len('synthetic scope hello'))
    print('Second independent GTK entry exact actual text and Return verified',flush=True)
   finally:
    if entry.returncode is None:entry.terminate();await entry.wait()
   done.set_result(True)
   await ws.wait_closed()
  except BaseException as e:
   if not done.done():done.set_exception(e)
   raise
 async with serve(handler,'127.0.0.1',0,max_size=8*1024*1024) as server:
  port=server.sockets[0].getsockname()[1]
  brain=f'ws://127.0.0.1:{port}/v1/session'
  env=dict(os.environ,FREEFALL_OWNER_TOKEN=TOKEN,FREEFALL_OWNER_BRAIN=brain)
  proc=await asyncio.create_subprocess_exec(BINARY,'--owner-pipe',stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=None,env=env)
  async def ctrl(m):
   proc.stdin.write((json.dumps(m)+'\n').encode());await proc.stdin.drain()
  await ctrl({'kind':'open','selection':{'brain_url':brain,'mode':'drive','display':choice['id'],'private':None,'drive_selected':True,'direct_review':REVIEW}})
  async def ui():
   while line:=await proc.stdout.readline():
    m=json.loads(line)
    print('fixture owner event',m['type'],flush=True)
    if m['type']=='notice':print('fixture native notice',m['message'],flush=True)
    if m['type']=='direct_consent_request':
     assert m['evidence']['review']==REVIEW and m['evidence']['display']==choice['id'] and m['evidence']['source']=='x11'
     await ctrl({'kind':'direct_consent','id':m['id'],'accepted':True,'evidence':m['evidence']})
    elif m['type']=='ready':print('Original owner typed exact private review/consent and ready',flush=True)
    elif m['type']=='error':
     if not done.done():done.set_exception(RuntimeError('owner error: '+m['message']))
    # no private data emitted; synthetic reports only
  u=asyncio.create_task(ui())
  async def monitor():
   await proc.wait()
   if not done.done():done.set_exception(RuntimeError(f'owner exited early {proc.returncode}'))
  mon=asyncio.create_task(monitor())
  try: await asyncio.wait_for(done,45)
  finally:
   if proc.returncode is None:
    try:
     await ctrl({'kind':'stop'});proc.stdin.close();await proc.stdin.wait_closed()
    except (BrokenPipeError,ConnectionResetError):pass
    try:await asyncio.wait_for(proc.wait(),5)
    except TimeoutError:proc.kill();await proc.wait()
   await u
   assert proc.returncode==0, f'owner exit {proc.returncode}'
asyncio.run(main())
srv.shutdown()
