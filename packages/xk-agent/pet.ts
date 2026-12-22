// Private stdio bridge. Process configuration fixes text or visual scope. Closing stdin revokes the entire session,
// including a model request currently blocking the line reader.
import { createInterface } from 'node:readline'
import { DshTurnFailure, withSession } from './agent.ts'

const input = createInterface({input:process.stdin, crlfDelay:Infinity})
// Subscribe before the first await. Host can write immediately after spawn.
const lines = input[Symbol.asyncIterator]()
const stop = new AbortController()
input.once('close', () => stop.abort())
const visual = process.env.XK_DSH_SURFACE === 'visual'
const apiKey = process.env.DEEPSEEK_API_KEY ?? ''
const testPort = process.env.XK_FIXTURE_PORT
try {
  await withSession({signal:stop.signal, apiKey, freshTurns:visual,
    testPort:testPort === undefined ? undefined : Number(testPort)}, async ask => {
    for await (const line of lines) {
      const {id, goal, png} = JSON.parse(line)
      if (typeof id !== 'string' || typeof goal !== 'string' || [...goal].length > (visual ? 32000 : 2000))
        throw new Error('Invalid turn')
      if (visual ? (typeof png !== 'string' || !png.startsWith('iVBORw0KGgo') || png.length > 8000000)
          : png !== undefined) throw new Error('Invalid channel')
      const deadline = setTimeout(() => stop.abort(), 60000)
      try {
        const reply = await ask(goal, visual ? Buffer.from(png, "base64") : undefined)
        stop.signal.throwIfAborted()
        process.stdout.write(JSON.stringify({id, ...reply}) + '\n')
      } catch (error) {
        if (stop.signal.aborted || !(error instanceof DshTurnFailure)) throw error
        // Fixed enum in a private envelope bound to this request; never
        // serialize a provider/SDK error, status body, credential or path.
        process.stdout.write(JSON.stringify({id, kind:'turn_failure', category:error.category}) + '\n')
        break  // failed session is never resumed or replayed
      } finally { clearTimeout(deadline) }
    }
  })
} catch {
  if (!stop.signal.aborted) process.exitCode = 1
} finally {
  input.close()
  process.stdin.unref()
}
