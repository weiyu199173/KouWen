import test from 'node:test'
import assert from 'node:assert/strict'
import {workspaceWitness} from '../workspace-scope.mjs'

function fixture(){
  let workspace={id:'w',defaultEnvironmentId:'env',path:'/approved'}
  let env={id:'env',resources:[{kind:'dir',path:'/approved'}],updatedAt:'one'}
  const store={get:id=>id===env.id?env:undefined,mainDirectory:id=>store.get(id)?.resources[0].path}
  const registry={get:id=>id===workspace.id?workspace:undefined,environments:store}
  return {registry,workspace,env,swap:()=>{workspace={...workspace}},replace:v=>{env=v}}
}
test('rc.1 checks exact single directory and registry/Workspace/Environment generation',()=>{
  const f=fixture(),w=workspaceWitness(f.registry,'w','/approved')
  assert.ok(w?.current())
  assert.equal(workspaceWitness(f.registry,'w','/other'),null)
  f.env.resources.push({kind:'dir',path:'/extra'})
  assert.equal(w.current(),false)
  assert.equal(workspaceWitness(f.registry,'w','/approved'),null)
  // A legacy .path cannot bypass the real environment store.
  assert.equal(f.workspace.path,'/approved')
  f.env.resources.pop();f.env.updatedAt='two'
  assert.equal(w.current(),false)
  const fresh=workspaceWitness(f.registry,'w','/approved')
  assert.ok(fresh.current());f.swap();assert.equal(fresh.current(),false)
})
test('all rc.1 missing/mismatched resources or ambiguous store are denied',()=>{
  const f=fixture()
  for(const resources of [[],[{kind:'file',path:'/approved'}],[{kind:'dir',path:'/approved',other:true}]]){
    f.env.resources=resources;assert.equal(workspaceWitness(f.registry,'w','/approved'),null)
  }
  f.env.resources=[{kind:'dir',path:'/approved'}];f.workspace.defaultEnvironmentId='else'
  assert.equal(workspaceWitness(f.registry,'w','/approved'),null)
  delete f.workspace.defaultEnvironmentId
  assert.equal(workspaceWitness(f.registry,'w','/approved'),null)
})
test('rc.1 candidate rejects legacy-only path instead of silently falling back',()=>{
  const old={id:'old',path:'/approved'},registry={get:()=>old}
  assert.equal(workspaceWitness(registry,'old','/approved'),null)
})
