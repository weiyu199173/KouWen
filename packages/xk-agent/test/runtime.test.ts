import test from 'node:test'
import assert from 'node:assert/strict'
import { createServer, type ServerResponse } from 'node:http'
import { once } from 'node:events'
import fsPromises, { copyFile, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { syncBuiltinESMExports } from 'node:module'
import { join } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { composeEntries, loadOverlayPatches } from '@deepseek-ai/dsh-app-boot'
import { propose, withSession, textProgressObserver, type TextProgress } from '../agent.ts'

const apiKey = 'offline-fixture'
const png = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=', 'base64')

function sendSuggestion(res: ServerResponse, truncate = false) {
  res.writeHead(200, {'content-type':'text/event-stream'})
  const events = [
    {type:'message_start', message:{id:'msg_xk', model:'deepseek-flash', usage:{input_tokens:3,output_tokens:0}}},
    {type:'content_block_start', index:0, content_block:{type:'text',text:''}},
    {type:'content_block_delta', index:0, delta:{type:'text_delta',text:'建议等待'}},
    {type:'content_block_stop', index:0},
    {type:'message_delta', delta:{stop_reason:'end_turn'}, usage:{output_tokens:1}},
    {type:'message_stop'},
  ]
  for (const e of events.slice(0, truncate ? 3 : 6))
    res.write(`event: ${e.type}\ndata: ${JSON.stringify(e)}\n\n`)
  res.end()
}

test('no credential forwarding to fixtures or processing revoked turns', async () => {
  const request = {goal: 'hello', apiKey, testPort: 1, signal: AbortSignal.abort()}
  await assert.rejects(propose(request), {name: 'AbortError'})
  await assert.rejects(propose({...request, apiKey: 'other', signal: new AbortController().signal}), /Invalid fixture/)
})

test('native text fixture key without its loopback receiver is denied before any SDK setup', async t => {
  // Even if this check regresses, forbid the first SDK setup primitive.
  // The test cannot create a harness, spawn it or contact a real endpoint.
  const blocker = t.mock.method(fsPromises, 'mkdtemp', async () => {
    throw new Error('test forbids any SDK setup')
  })
  syncBuiltinESMExports()
  try {
    // Prove the linked named builtin export is also blocked.
    await assert.rejects(mkdtemp('never-created'), /test forbids any SDK setup/)
    blocker.mock.resetCalls()
    let used = false
    for (const key of [apiKey, ' offline-fixture ']) {
      await assert.rejects(withSession({apiKey:key,nativeTextOnly:true,signal:new AbortController().signal},
        async () => { used=true }), /Native text fixture requires a loopback receiver/)
    }
    assert.equal(blocker.mock.callCount(),0)
    assert.equal(used,false)
  } finally {
    blocker.mock.restore()
    syncBuiltinESMExports()
  }
})

for (const mode of ['complete', 'stop', 'truncate']) {
  test('real DSH + loopback Messages / ' + mode, async t => {
    const controller = new AbortController()
    const requests: string[] = []
    const uploads: Buffer[] = []
    const server = createServer(async (req, res) => {
      const chunks = []
      for await (const chunk of req) chunks.push(chunk)
      const body = Buffer.concat(chunks)
      if (req.url?.endsWith('/files')) {
        uploads.push(body)
        // Exercise the provider's inline fallback without accepting remote storage.
        res.writeHead(404)
        res.end()
        return
      }
      assert.equal(req.headers['x-deepseek-harness-subagent-parent-session-id'], undefined)
      requests.push(body.toString())
      if (mode === 'stop') { controller.abort(); res.end(); return }
      sendSuggestion(res, mode === 'truncate')
    })
    server.listen(0, '127.0.0.1')
    await once(server,'listening')
    t.after(() => {server.close(); server.closeAllConnections()})
    const address = server.address()
    assert.ok(address && typeof address !== 'string')
    const task = propose({apiKey, goal:'/help 核对当前画面', png: mode === 'complete' ? png : undefined,
      testPort:address.port, signal:AbortSignal.any([controller.signal, AbortSignal.timeout(20000)])})
    if (mode === 'complete') {
      assert.deepEqual(await task, {kind:'suggestion', text:'建议等待'})
      const image = JSON.parse(requests[0]).messages[0].content.find((item: {type:string}) => item.type === 'image')
      assert.equal(image.source.media_type, 'image/webp')
      const webp = Buffer.from(image.source.data, 'base64')
      assert.equal(webp.toString('ascii', 8, 12), 'WEBP')
      assert.equal(uploads.length, 1)
      assert.ok(uploads[0].includes(webp))
    } else await assert.rejects(task)
    assert.equal(requests.length, 1)
    const data = JSON.parse(requests[0])
    assert.deepEqual(data.tools ?? [], [])
    assert.equal(Object.hasOwn(data, 'dsh_session_log'), false)
    assert.equal(Object.hasOwn(data, 'dsh_plugin_packages'), false)
    assert.equal(data.model, 'deepseek-flash')
    assert.match(requests[0], /虚空叩问/)
    assert.match(requests[0], /核对当前画面/)
  })
}

// This synthetic Files API only records local requests and returns fixed objects.
// In particular, the DELETE route has no storage or side effects.
for (const mode of ['upload', 'quota'] as const) {
  test('real DSH Files consent / ' + mode, async t => {
    const requests: string[] = []
    const uploads: Array<{mime: string, bytes: Uint8Array}> = []
    const messages: string[] = []
    const existing = {
      type: 'file', id: 'file_synthetic_existing', mime_type: 'image/webp',
      size_bytes: 1, created_at: '2025-01-01T00:00:00Z', filename: 'dsh-synthetic-existing.webp',
    }
    const server = createServer(async (req, res) => {
      try {
        const path = new URL(req.url ?? '/', 'http://127.0.0.1').pathname
        const route = req.method + ' ' + path
        requests.push(route)
        const buffers: Buffer[] = []
        for await (const chunk of req) buffers.push(chunk)
        const body = Buffer.concat(buffers)
        const sendJSON = (status: number, value: object) => {
          res.writeHead(status, {'content-type':'application/json'})
          res.end(JSON.stringify(value))
        }
        if (req.method === 'POST' && path.endsWith('/files')) {
          const form = await new Response(new Uint8Array(body), {
            headers: {'content-type': req.headers['content-type'] ?? ''},
          }).formData()
          const file = form.get('file')
          if (!(file instanceof File)) return sendJSON(400, {error:{message:'invalid test input'}})
          uploads.push({mime:file.type, bytes:new Uint8Array(await file.arrayBuffer())})
          if (mode === 'quota') return sendJSON(400, {error:{message:'storage quota reached'}})
          return sendJSON(200, {
            ...existing, id:'file_synthetic_upload', size_bytes:file.size,
            created_at:new Date().toISOString(),
          })
        }
        if (req.method === 'GET' && path.endsWith('/files'))
          return sendJSON(200, {data:[existing], has_more:false})
        if (req.method === 'DELETE' && path.endsWith('/files/' + existing.id))
          return sendJSON(200, {id:existing.id, type:'file_deleted'})
        if (req.method === 'POST' && path.endsWith('/messages')) {
          messages.push(body.toString())
          sendSuggestion(res)
          return
        }
        sendJSON(404, {error:{message:'unexpected test route'}})
      } catch {
        res.writeHead(500).end()
      }
    })
    server.listen(0, '127.0.0.1')
    await once(server, 'listening')
    t.after(() => {server.close(); server.closeAllConnections()})
    const address = server.address()
    assert.ok(address && typeof address !== 'string')
    const result = await propose({
      apiKey, png, goal:'仅核对一张合成图片', testPort:address.port,
      signal:AbortSignal.timeout(20000),
    })
    assert.deepEqual(result, {kind:'suggestion', text:'建议等待'})
    assert.deepEqual(requests.map(route => route.replace(/^POST .*\/(files|messages)$/, 'POST /$1')),
      ['POST /files', 'POST /messages'])
    assert.equal(uploads[0]?.mime, 'image/webp')
    const data = JSON.parse(messages[0])
    assert.deepEqual(data.tools ?? [], [])
    assert.equal(Object.hasOwn(data, 'dsh_session_log'), false)
    assert.equal(Object.hasOwn(data, 'dsh_plugin_packages'), false)
    const image = data.messages[0].content.find((block: {type: string}) => block.type === 'image')
    if (mode === 'upload') {
      assert.deepEqual(image?.source, {type:'file', file_id:'file_synthetic_upload'})
    } else {
      assert.equal(image?.source.type, 'base64')
      assert.equal(image.source.media_type, 'image/webp')
      assert.deepEqual(new Uint8Array(Buffer.from(image.source.data, 'base64')), uploads[0].bytes)
    }
  })
}

test('installed sdk-minimal and the exact desktop overlay compose with three rows disabled', () => {
  const base = loadOverlayPatches('dsh', fileURLToPath(import.meta.resolve('@deepseek-ai/dsh-sdk-minimal/cordis.patch.yml')))
  const overlay = loadOverlayPatches('dsh', fileURLToPath(new URL('../desktop.patch.yml', import.meta.url)))
  const warnings: string[] = []
  const entries = composeEntries([base, overlay], msg=>warnings.push(msg))
  for (const id of ['session-log-deepseek','plugin-package-inventory-deepseek','image-offload']) {
    assert.equal(composeEntries([base]).filter(r=>r.id===id && r.disabled!==true).length,1)
    assert.equal(entries.filter(r=>r.id===id && r.disabled===true).length,1)
  }
  assert.deepEqual(warnings,[])
  // This checks the real boot layer composition, not every live plugin instance or header.
})

test('over-budget synthetic image fails before upload/messages, not a successful text surrogate',async t=>{
  const app = fileURLToPath(new URL('..', import.meta.url))
  // Isolate the changed test-only budget from the actual production patch;
  // below app/ to use its exact pinned dependencies without installing again.
  const tmp = await mkdtemp(join(app,'.budget-fixture-'))
  t.after(()=>rm(tmp,{recursive:true,force:true}))
  await copyFile(join(app,'agent.ts'),join(tmp,'agent.ts'))
  const real = await readFile(join(app,'desktop.patch.yml'),'utf8')
  assert.equal(real.match(/fileUploadMaxRetries: 0/g)?.length,1)
  await writeFile(join(tmp,'desktop.patch.yml'),real.replace('fileUploadMaxRetries: 0',
      'fileUploadMaxRetries: 0\n    maxRequestFilesBytes: 1\n    imageOffloadByteQuantum: 1'))
  const {propose: bounded} = await import(pathToFileURL(join(tmp,'agent.ts')).href)
  const routes: string[]=[]
  const server=createServer((req,res)=>{
    req.resume()
    routes.push(req.url?.replace(/.*\//,'') ?? '')
    if (req.url?.endsWith('/messages')) sendSuggestion(res)
    else {res.writeHead(404);res.end()}
  })
  server.listen(0,'127.0.0.1');await once(server,'listening')
  t.after(()=>{server.close();server.closeAllConnections()})
  const address=server.address();assert.ok(address && typeof address!=='string')
  const options=()=>({apiKey,goal:'仅合成预算验证',testPort:address.port,signal:AbortSignal.timeout(15000)})
  // Prove the constrained profile actually starts and the receiver is reachable.
  assert.deepEqual(await bounded(options()),{kind:'suggestion',text:'建议等待'})
  assert.deepEqual(routes,['messages']);routes.length=0
  await assert.rejects(bounded({...options(),png}))
  assert.deepEqual(routes,[]) // no Files upload, no Messages dispatch or text-only retry
})

test('public text progress enum ignores descendants, duplicates, interrupted and reasoning-only messages; observer cannot reject turn',()=>{
  const ctrl=new AbortController(), observed:TextProgress[]=[]
  const progress=textProgressObserver('root',ctrl.signal,stage=>{observed.push(stage);throw Error('fixture observer error')})
  const notify=(type:string,seq:number,data:unknown={},sessionId='root')=>
    progress({method:'session.event',params:{sessionId,event:{type,seq,data}}})
  notify('step/start',1) // no inbox proof
  notify('agent/inbox/spliced',2,{},'child')
  notify('agent/inbox/spliced',3)
  notify('step/start',4)
  notify('step/start',4)
  notify('assistant/message',5,{interrupted:true,message:{content:[{type:'text',text:'not shown'}]}})
  notify('assistant/message',6,{message:{content:[{type:'reasoning',text:'no private reasoning'}]}})
  notify('assistant/message',7,{message:{content:[{type:'text',text:'public answer'}]}})
  ctrl.abort();notify('assistant/message',8,{message:{content:[{type:'text',text:'late'}]}})
  assert.deepEqual(observed,['sdk_received','model_step','text_formed'])
})

test('real locked SDK native text reports actual durable stages without text or extra HTTP',async t=>{
  const stages:TextProgress[]=[]
  let requests=0, beforeReply:TextProgress[]=[]
  const server=createServer(async(req,res)=>{
    for await (const _ of req) { /* fixture only, body not recorded */ }
    requests++
    assert.equal(req.url,'/v1/messages')
    // A real delayed local receiver supplies no synthetic application progress.
    // The official SDK queue and step events should arrive before its response.
    await new Promise(resolve=>setTimeout(resolve,250))
    beforeReply=[...stages]
    sendSuggestion(res)
  })
  server.listen(0,'127.0.0.1');await once(server,'listening')
  t.after(()=>{server.close();server.closeAllConnections()})
  const a=server.address();assert.ok(a&&typeof a!=='string')
  const reply=await withSession({nativeTextOnly:true,apiKey,testPort:a.port,signal:AbortSignal.timeout(20000)},
    ask=>ask('虚构文字进展',undefined,stage=>stages.push(stage)))
  assert.deepEqual(beforeReply,['sdk_received','model_step'])
  assert.deepEqual(stages,['sdk_received','model_step','text_formed'])
  assert.equal(requests,1)
  assert.deepEqual(reply,{kind:'suggestion',text:'建议等待'})
})
