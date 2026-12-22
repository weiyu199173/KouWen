import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { copyFile, mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import test from 'node:test'

const source = dirname(import.meta.dirname)
const cli = '@deepseek-ai/dsh', sdk = '@deepseek-ai/dsh-sdk-client'

async function fixture(t) {
  const root = await mkdtemp(join(tmpdir(), '本地安装 check '))
  t.after(() => rm(root, {recursive:true, force:true}))
  for (const name of ['cli.ts','install-check.ts','agent.ts','pet.ts','desktop.patch.yml','package.json','package-lock.json'])
    await copyFile(join(source, name), join(root, name))
  const pins = JSON.parse(await readFile(join(root,'package.json'), 'utf8')).dependencies
  async function files(name) {
    const dir = join(root,'node_modules',name)
    await mkdir(join(dir,'lib'), {recursive:true})
    const entry = name === cli ? 'lib/bin.js' : 'lib/client.js'
    const pkg = {name, version:pins[name], type:'module',
      ...(name === cli ? {bin:{dsh:'./'+entry}} : {exports:'./'+entry})}
    await writeFile(join(dir,'package.json'), JSON.stringify(pkg))
    // If the diagnostic executes this package it cannot report success.
    await writeFile(join(dir,entry), "throw Error('DO_NOT_LOAD_FAKE_PACKAGE')")
    return dir
  }
  function run(args, key = undefined) {
    const env = {...process.env}
    delete env.DEEPSEEK_API_KEY; delete env.NODE_OPTIONS; delete env.NODE_PATH
    if (key) env.DEEPSEEK_API_KEY = key
    const r = spawnSync(process.execPath, [join(root,'cli.ts'), ...args], {
      env, cwd:tmpdir(), encoding:'utf8', input:'', timeout:5000,
    })
    assert.ifError(r.error)
    assert.equal(r.signal, null)
    assert.ok(!(r.stdout + r.stderr).includes(root))
    return r
  }
  function check(expected) {
    const r = run(['--check-install'])
    assert.equal(r.status, expected.length ? 1 : 0, r.stderr)
    assert.equal(r.stderr, '')
    assert.deepEqual(JSON.parse(r.stdout), {kind:'local-dsh-entry-files', failed:expected, dshStarted:false})
  }
  return {root, files, run, check}
}

test('clean offline checkout: no credential needed, no raw loader exception', async t => {
  const {run,check} = await fixture(t)
  check([cli, sdk])
  for (const args of [[], ['--send-goal'], ['--check-install','--send-goal']]) {
    const r = run(args)
    assert.equal(r.status, 2)
    assert.equal(r.stdout, '')
    assert.match(r.stderr, /--send-goal/)
  }
  const r = run(['--send-goal'], 'offline-test-sentinel')
  assert.equal(r.status, 1)
  assert.match(r.stderr, /--check-install/)
  assert.ok(!r.stderr.includes('offline-test-sentinel'))
})

test('direct entry files: no execution, missing resources and mismatched version rejected', async t => {
  const {root,files,check} = await fixture(t)
  const command = await files(cli), client = await files(sdk)
  check([])
  await rm(join(root,'desktop.patch.yml')); check(['desktop.patch.yml'])
  await writeFile(join(root,'desktop.patch.yml'), 'synthetic fixture')
  await rm(join(command,'lib','bin.js')); check([cli])
  await files(cli)
  await rm(join(client,'lib','client.js')); check([sdk])
  await files(sdk)
  const meta = JSON.parse(await readFile(join(client,'package.json'),'utf8'))
  await writeFile(join(client,'package.json'), JSON.stringify({...meta, version:'0.0.0'})); check([sdk])
  await writeFile(join(root,'package-lock.json'), '{'); check(['package-lock.json'])
})
