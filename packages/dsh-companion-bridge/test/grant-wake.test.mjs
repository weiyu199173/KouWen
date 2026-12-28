import test from 'node:test'
import assert from 'node:assert/strict'
import {mkdtemp,chmod,writeFile,rename,rm} from 'node:fs/promises'
import {join} from 'node:path'
import {tmpdir} from 'node:os'
import {watchGrantPublication} from '../index.mjs'

test('existing paired grant publication wakes before the fallback timer',async()=>{
  const root=await mkdtemp(join(tmpdir(),'kouwen-grant-wake-'))
  await chmod(root,0o700)
  let count=0,resolveWake,timeout
  const notified=new Promise(resolve=>{resolveWake=resolve})
  // Keep the fallback much longer than the test bound. The initial read
  // proves startup, and only a real fs notification can satisfy this test.
  const stop=watchGrantPublication(root,()=>{if(++count===2)resolveWake()},{fallbackMs:10000})
  try{
    await new Promise(resolve=>setImmediate(resolve))
    assert.equal(count,1)
    await writeFile(join(root,'grant.tmp'),'synthetic wake only',{mode:0o600})
    await rename(join(root,'grant.tmp'),join(root,'grant.json'))
    await Promise.race([notified,new Promise((_,reject)=>{timeout=setTimeout(()=>reject(Error('grant notification missing')),1500)})])
    assert.ok(count>=2)
    stop()
    const stopped=count
    await writeFile(join(root,'speech-grant.json'),'synthetic second wake',{mode:0o600})
    await new Promise(resolve=>setTimeout(resolve,40))
    assert.equal(count,stopped,'disposed watcher may not poll again')
  }finally{clearTimeout(timeout);stop();await rm(root,{recursive:true,force:true})}
})

test('missing private directory retains bounded polling fallback',async()=>{
  const parent=await mkdtemp(join(tmpdir(),'kouwen-missing-grant-'))
  let count=0,resolveWake,timeout
  const notified=new Promise(resolve=>{resolveWake=resolve})
  const stop=watchGrantPublication(join(parent,'absent'),()=>{if(++count===2)resolveWake()},{fallbackMs:10})
  try{
    await Promise.race([notified,new Promise((_,reject)=>{timeout=setTimeout(()=>reject(Error('fallback missing')),1000)})])
    assert.ok(count>=2)
  }finally{clearTimeout(timeout);stop();await rm(parent,{recursive:true,force:true})}
})
