#!/usr/bin/env python3
"""Measure the browser, app, and real local CPU engine without an online service."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
from playwright.sync_api import sync_playwright

from qualify_portable_chat import close_process, clean_env, read_origin, staged, sha, LIGHT_SHA, PROFILES
CASES = {'arithmetic': ('只输出阿拉伯数字：19加23等于多少？', None, '42'),
         'document': ('活动在哪里集合？只输出地点。','通知：活动集合地点是星火站。办公室地址在晨光站。', '星火站')}
PROBE = """
(() => {
  let start = null;
  let first = null;
  let final = null;
  window.voidMeasure = () => ({first,final});
  const probe = () => {
    if (start === null) return;
    const reply = document.querySelector('article.theirs');
    const part = document.getElementById('streamText');
    if (first === null && (reply || (part && !part.parentElement.hidden && part.textContent.trim()))) {
      first = Math.round(performance.now() - start);
    }
    if (final === null && reply) final = Math.round(performance.now() - start);
  };
  const wire = () => {
    document.getElementById('send').addEventListener('click', () => { start = performance.now(); }, true);
    new MutationObserver(probe).observe(document.body, {subtree:true,childList:true,characterData:true,attributes:true});
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wire, {once:true});
  else wire();
})();
"""
def run(args):
    model = args.model.resolve()
    if sha(model) != LIGHT_SHA:
        raise ValueError("Expected the portable release's official 1.5B GGUF and checksum")
    output=[]
    with tempfile.TemporaryDirectory(prefix='虚空 流屏验证 ') as t, sync_playwright() as pw:
        temp=Path(t)
        app=staged(args.bundle.resolve(),model,temp)
        app.write_bytes(args.app.read_bytes())
        browser=pw.chromium.launch(executable_path=str(args.browser.resolve()) if args.browser else None,
                                   args=['--no-proxy-server'])
        profiles = [(x,*PROFILES[x]) for x in args.profile or ['balanced','legacy']]
        for profile,threads,ctx in profiles:
          for name,stream in [('arithmetic',False),('arithmetic',True),('document',True),('document',False)]:
            # A freshly started engine for every case; otherwise llama.cpp
            # prompt caching makes the second submission incomparable.
            proc=subprocess.Popen([str(app),'-threads',str(threads),'-ctx',str(ctx),'-stream-preview'],cwd=temp,env=clean_env(),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
            port=None
            try:
                origin,port=read_origin(proc,90)
                question,excerpt,answer=CASES[name]
                page=browser.new_page(viewport={'width':390,'height':770})
                network=[]; errors=[]
                page.on('request',lambda req: network.append(req.url))
                page.on('pageerror',lambda e: errors.append(str(e)))
                page.route('**/*',lambda route: route.continue_() if route.request.url.startswith(origin+'/') else route.abort())
                page.add_init_script(PROBE)
                try:
                    page.goto(origin+'/')
                    if stream: page.locator('#streamChoice').check()
                    else: page.locator('#streamChoice').uncheck()
                    if excerpt is not None:
                        page.locator('#document').set_input_files({'name':'测试.md','mimeType':'text/plain','buffer':excerpt.encode()})
                        page.locator('#excerpt').fill(excerpt)
                    page.locator('#input').fill(question)
                    page.locator('#send').click()
                    page.locator('article.theirs').wait_for(timeout=125000)
                    page.evaluate("new Promise(requestAnimationFrame)")
                    result=page.evaluate('voidMeasure()')
                    assert 0 < result['first'] <= result['final'],result
                    reply=page.locator('article.theirs').text_content()
                    receipt=page.locator('article.theirs .excerptReceipt')
                    if excerpt is not None:
                        assert not receipt.locator('pre').is_visible()
                        receipt.locator('summary').click()
                        assert receipt.locator('pre').text_content() == excerpt
                    else:
                        assert receipt.count()==0
                    assert page.locator('article.theirs > p').text_content().strip().rstrip('。！') == answer,reply
                    assert not errors and all(u.startswith(origin+'/') for u in network),(errors,network)
                    calls=[u for u in network if '/api/chat' in u]
                    assert calls == [origin+('/api/chat/stream' if stream else '/api/chat')], calls
                    row=dict(profile=profile,threads=threads,context=ctx,case=name,streaming=stream,expected=answer,
                             first_s=result['first']/1000,completed_s=result['final']/1000,source_receipt=excerpt is not None)
                    output.append(row)
                    print(json.dumps(row,ensure_ascii=False),flush=True)
                finally: page.close()
            finally:
                close_process(proc,port)
                proc.stdout.close()
        browser.close()
    args.output.write_text(json.dumps({
      'scope': 'Headless Chromium; verified 1.5B GGUF; synthetic local prompts; one fresh local engine per case; operating system disk cache not controlled; descriptive only',
      'timing': 'Submit-to-model-text visible DOM update (not frame paint or full latency guarantee)',
      'rows': output},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--app', required=True, type=Path, help='Built experimental void binary for this host')
    p.add_argument('--bundle', required=True, type=Path, help='Verified same-host native bundle')
    p.add_argument('--model', required=True, type=Path)
    p.add_argument('--browser', type=Path, help='Optional Playwright-compatible headless Chromium')
    p.add_argument('--profile', action='append', choices=list(PROFILES))
    p.add_argument('--output', required=True, type=Path)
    run(p.parse_args())
