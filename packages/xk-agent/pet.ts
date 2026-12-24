// Private stdio bridge. Process configuration fixes text or visual scope. Closing stdin revokes the entire session,
// including a model request currently blocking the line reader.
import { createInterface } from 'node:readline'

const input = createInterface({input:process.stdin, crlfDelay:Infinity})
// Subscribe before the first await. Host can write immediately after spawn.
const lines = input[Symbol.asyncIterator]()
const stop = new AbortController()
// An owner's EOF is an immediate veto, not evidence that the SDK has
// stopped. Bound this direct bridge's own cleanup when the SDK ignores
// abort. No new request/answer is admitted; remote outcomes stay unknown.
input.once('close', () => {
  stop.abort()
  // The SDK may return without releasing every handle. Healthy shutdown
  // exits naturally; a still-live direct bridge retains this unref'ed fuse.
  setTimeout(() => process.exit(1), 1500).unref()
})
const visual = process.env.XK_DSH_SURFACE === 'visual'
const apiKey = process.env.DEEPSEEK_API_KEY ?? ''
const testPort = process.env.XK_FIXTURE_PORT
const relayPort = process.env.XK_DSH_BOUND_RELAY_PORT
const nativeTextOnly = process.env.XK_DSH_NATIVE_TEXT_ONLY === '1'
const publicSearch = process.env.XK_DSH_PUBLIC_SEARCH
const scopeRequestFlag=process.env.XK_DSH_SCOPE_REQUEST_FIXTURE
const scopeRequestFixture=scopeRequestFlag==='1'?true:undefined
const scopeProgressFlag=process.env.XK_DSH_SCOPE_REQUEST_PROGRESS
const scopeRequestProgress=scopeProgressFlag==='1'
// Adapted from Freefall SeenCommands.swift (67d375713405aab12cea4bc5eadab121d822af71,
// MIT, Copyright (c) 2026 Freefall contributors; see docs/licenses/Freefall-MIT.txt).
// A complete private request, unlike a streaming delta, can be admitted only
// once in this worker. Do not forget old ids and reopen replay permission:
// retire the worker when its fixed bound is reached. A new explicit Host
// request may open a new worker; no answer or action is replayed on failure.
const MAX_REQUESTS = 4096
const seen = new Set<string>()
// One SDK worker may answer multiple requests inside one host delegation
// revision, but it never carries conversation history across that boundary.
// The unbound standalone CLI remains a separate protocol mode.
let workerScope: string | undefined
// An empty or withdrawn pipe is not permission to import/start the SDK.
function turnFrom(line: string) {
  const turn = JSON.parse(line)
  if (!turn || typeof turn !== 'object' || Array.isArray(turn)) throw new Error('Invalid turn')
  const expected = visual ? ['id', 'goal', 'png'] : ['id', 'goal']
  const scoped = Object.hasOwn(turn, 'taskId') || Object.hasOwn(turn, 'revision')
  if(scopeRequestFixture&&!scoped)throw new Error('Desktop request requires exact Host identity')
  if (scoped) expected.push('taskId', 'revision')
  if (Object.keys(turn).length !== expected.length || !expected.every(key => Object.hasOwn(turn, key)))
    throw new Error('Invalid turn')
  const {id, goal, png} = turn
  // Both the text Host and the isolated visual model issue 12 random bytes
  // encoded as lowercase hex. This is a request id, not an execution permit.
  if (typeof id !== 'string' || !/^[0-9a-f]{24}$/.test(id) ||
      typeof goal !== 'string' || !goal.trim() || [...goal].length > (visual ? 32000 : 2000))
    throw new Error('Invalid turn')
  if (visual && (typeof png !== 'string' || !png.startsWith('iVBORw0KGgo') || png.length > 8000000))
    throw new Error('Invalid channel')
  const {taskId, revision} = turn
  if (scoped && (typeof taskId !== 'string' || !/^[0-9a-f]{32}$/.test(taskId)
      || !Number.isSafeInteger(revision) || revision < 1)) throw new Error('Invalid delegation')
  const scope = scoped ? taskId + ':' + revision : 'standalone'
  if (workerScope !== undefined && workerScope !== scope) throw new Error('Retired delegation')
  workerScope = scope
  // Echo only host-supplied metadata on the private pipe; ask() receives goal/PNG alone.
  const metadata = scoped ? {taskId, revision} : {}
  stop.signal.throwIfAborted()
  if (seen.has(id) || seen.size >= MAX_REQUESTS) throw new Error('Retired request')
  seen.add(id)
  return {id, goal, png, metadata}
}
async function runAdmitted() {
  if (nativeTextOnly && (visual || relayPort !== undefined)) throw new Error('Invalid native text channel')
  if(scopeRequestFlag!==undefined&&(!scopeRequestFixture||nativeTextOnly||visual||relayPort!==undefined||publicSearch!==undefined||apiKey!=='offline-fixture'||testPort===undefined))
    throw new Error('Invalid isolated desktop scope request channel')
  if(scopeProgressFlag!==undefined&&(!scopeRequestProgress||!scopeRequestFixture))
    throw new Error('Invalid isolated voice scope request progress')
  const first = await lines.next()
  if (first.done) return
  let turn = turnFrom(first.value)
  stop.signal.throwIfAborted()
  const { DshTurnFailure, withSession } = await import('./agent.ts')
  stop.signal.throwIfAborted()
  let finalizedRequest:object|undefined
  await withSession({signal:stop.signal, apiKey, freshTurns:visual, nativeTextOnly,scopeRequestFixture,
    relayPort:relayPort === undefined ? undefined : Number(relayPort),
    testPort:testPort === undefined ? undefined : Number(testPort),
    publicSearch:publicSearch===undefined?undefined:JSON.parse(publicSearch)}, async ask => {
    while (!stop.signal.aborted) {
      const {id, goal, png, metadata} = turn
      const deadline = setTimeout(() => stop.abort(), 60000)
      try {
        let sequence=0
        const reply = await ask(goal, visual ? Buffer.from(png, "base64") : undefined,
          (nativeTextOnly||scopeRequestProgress) && Object.hasOwn(metadata,'taskId') ? stage=>{
            if (!stop.signal.aborted)
              process.stdout.write(JSON.stringify({id,...metadata,kind:'progress',stage,sequence:++sequence})+'\n')
          } : undefined)
        stop.signal.throwIfAborted()
        if(scopeRequestFixture){finalizedRequest={id,...metadata,...reply};break}
        process.stdout.write(JSON.stringify({id, ...metadata, ...reply}) + '\n')
      } catch (error) {
        if (stop.signal.aborted || !(error instanceof DshTurnFailure)) throw error
        // Fixed enum in a private envelope bound to this request; never
        // serialize a provider/SDK error, status body, credential or path.
        process.stdout.write(JSON.stringify({id, ...metadata, kind:'turn_failure', category:error.category}) + '\n')
        break  // failed session is never resumed or replayed
      } finally { clearTimeout(deadline) }
      const next = await lines.next()
      if (next.done) break
      turn = turnFrom(next.value)
    }
  })
  // In this once-only profile, a successful private receipt is held until
  // the actual SDK session has closed. The original ordinary path is unchanged.
  if(finalizedRequest!==undefined){
    stop.signal.throwIfAborted()
    process.stdout.write(JSON.stringify(finalizedRequest)+'\n')
  }
}
try {
  await runAdmitted()
} catch {
  if (!stop.signal.aborted) process.exitCode = 1
} finally {
  input.close()
  process.stdin.unref()
}
