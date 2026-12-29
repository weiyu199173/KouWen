// Tests only. The rc.2 lane is loaded from the exact reviewed stable official
// AppImage's app.asar/dsh/node_modules. Do not point it at a user DSH Home.
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {isAbsolute,join} from 'node:path'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const root=process.env.XK_DSH_RC1_ASAR_MODULES
export const rc1=!!root
const hashes={
  'dsh-api-session-controller':'9641023b758beb5c2953a5d097bd849facbd3b8fa0519a53a165053fcdfc5ada',
  'dsh-llm':'b23434626938745477f239bec0910eacf9fc935853a08340fd0f5ba4014a9614',
  'dsh-llm-deepseek':'47d3f76b089877302b677603478948016acdbe8e3c980537a2b3430e974ae706',
  'dsh-session-store':'2b8945fa340e3b22fe29b2c28d9786affc3d1a2cfef283b4affa6ca627f2e2c6',
  'dsh-session-data':'e855af0d462880a939c00ac4d70b073e7dd3ec09da9bf535d7f89b5a341a10a0',
  'dsh-session':'4fd9e351238c1493a1adbdb7f714f8094a333c8e8e57464f271e3a75b7acd0f8',
  'dsh-agent':'e233ddc25a2a04da302c31cdbfdc008a2e0ec32149305203b0a4befd0e7d2d06',
  'dsh-agent-loop':'cdaa75fcde86dc1e6b7380862b8d38257114bef24338096434b9c570e4058b6c',
  'dsh-workspace':'e07856ead6f67269b41f547dfbdeaf3b976f2b3da61067e1d19f5c389124981e',
  'dsh-agent-default-model':'b85cc1c013af14d976ed4943cd16f65d4a2546627c7aa0b6b58992c7c55d6adc',
  'dsh-deepseek-account':'23f282775261fc30c27c6283245f57a03db6bd2c0916ddc6dda2828e4c689742',
  'dsh-llm-deepseek-account':'764b3a41e2cb7b635536928d7fb39f6574ab48c39a56fefac6154e9e561f1687',
  'dsh-llm-deepseek-api-key':'3b757bc8fa677ec489f10e73da7838e37acf048792b86323dd91275a3ad38be9',
  'cordis':'5941791d9e44c93c53f8a41c69401cf9fe34298dbec47cf0e4144df944f99853'
}
export function fixtureModuleUrl(name){
  if(!rc1)return new URL('../../xk-agent/node_modules/@deepseek-ai/'+name+'/lib/index.js',import.meta.url)
  assert.ok(isAbsolute(root)&&root.endsWith('/app.asar/dsh/node_modules'))
  const dir=join(root,'@deepseek-ai',name)
  const manifest=JSON.parse(readFileSync(join(dir,'package.json'),'utf8'))
  assert.equal(manifest.name,'@deepseek-ai/'+name)
  assert.equal(manifest.version,name==='cordis'?'4.3.0':'0.4.0-rc.2')
  const file=join(dir,'lib/index.js')
  assert.ok(hashes[name],name)
  assert.equal(createHash('sha256').update(readFileSync(file)).digest('hex'),hashes[name],name)
  return pathToFileURL(file)
}
export const fixtureModule=name=>import(fixtureModuleUrl(name))
export function fixtureWorkspace(id,path){
  const workspace={id,path,sessionIds:[]},workspaces={get:k=>k===workspace.id?workspace:undefined,archivedSessionIds:[]}
  workspace.defaultEnvironmentId='fixture-env'
  const env={id:workspace.defaultEnvironmentId,resources:[{kind:'dir',path}],updatedAt:'fixture-v1'}
  workspaces.environments={get:id=>id===env.id?env:undefined,mainDirectory:id=>id===env.id?env.resources[0].path:undefined}
  // Keep .path only on the test object to construct synthetic Session
  // headers; production's rc.1 witness explicitly ignores that field.
  return {workspace,workspaces,env}
}
