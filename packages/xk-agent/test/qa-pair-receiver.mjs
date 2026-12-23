// Explicit QA driver, not a product CLI or real-model runner.
import assert from 'node:assert/strict'
import {readFile, mkdtemp, rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {DeepSeekHarness} from '@deepseek-ai/dsh-sdk-client'
import {matchReferenceRoles, referenceLegend} from '../reference-pair.ts'

const cfg = JSON.parse(await readFile(process.argv[2],'utf8'))
assert.ok(Number.isSafeInteger(cfg.port)&&cfg.port>0&&cfg.port<65536)
assert.match(cfg.secret,/^kw-scope-[A-Za-z0-9_-]{24,}$/)
assert.ok(cfg.prompt.startsWith(referenceLegend+'\n用户目标\n'))
assert.equal(cfg.expected.length,2);assert.equal(cfg.samples.length,2)
const origin={}
const expected=cfg.expected.map(x=>({...x,origin}))
const samples=cfg.samples.map(x=>({role:x.role,ordinal:x.ordinal,origin,png:Buffer.from(x.png,'base64')}))
assert.ok(matchReferenceRoles({origin,expected,stillCurrent:()=>true},samples))
// Only host's independent per-write approval in the Python fixture may forward.
// The local receipt above intentionally has no external upload authority.
const home=await mkdtemp(join(tmpdir(),'kw-strict-pair-'))
const harness=new DeepSeekHarness({profile:'sdk-minimal',
    patches:[join(import.meta.dirname,'../desktop.patch.yml')],
    cwd:home,processCwd:home,dshHome:home,approvalRequests:true,model:'deepseek-flash',
    env:{HOME:home,USERPROFILE:home,TEMP:home,TMP:home,TMPDIR:home,PATH:process.env.PATH,
        SystemRoot:process.env.SystemRoot,DEEPSEEK_API_KEY:cfg.secret,
        DEEPSEEK_BASE_URL:'http://127.0.0.1:'+cfg.port}})
try {
  harness.client.start();harness.client.onRequest(async()=>({outcome:'rejected'}))
  const result=await harness.session().run([{type:'text',text:cfg.prompt},...samples.map(x=>({
      type:'image',mimeType:'image/png',data:x.png.toString('base64')}))])
  assert.equal(result.finishReason,'completed');assert.equal(result.finalResponse,'只观察')
  console.log('two role-bound images / local fixture response / no actual model')
} finally {
  try {await harness.close()} finally {await rm(home,{recursive:true,force:true})}
}
