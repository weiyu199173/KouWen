"""Execute the exact board-side JS with a controllable DOM, no browser or device."""
import json
import subprocess
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from desktop.qa.owned_point_window import OwnedWindowPointer

class BoardAdapter(unittest.TestCase):
    def test_owned_document_observations_do_not_queue_and_stop_on_leave(self):
        element=Mock()
        OwnedWindowPointer(element,SimpleNamespace(surface=SimpleNamespace(width=80,height=40)))
        source=element.evaluate_handle.call_args.args[0]
        program="""const vm=require('node:vm'), assert=require('node:assert/strict');
        const source=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
        class Target {constructor(){this.handlers=new Map()} addEventListener(k,f){if(!this.handlers.has(k))this.handlers.set(k,new Set);this.handlers.get(k).add(f)}
          removeEventListener(k,f){this.handlers.get(k)?.delete(f)} event(k,e){for(const f of [...(this.handlers.get(k)||[])])f(e)} n(k){return this.handlers.get(k)?.size??0}}
        let doc=new Target, win=new Target, element=new Target, now=1000, timers=new Map;
        doc.visibilityState='visible';Object.assign(element,{width:80,height:40,tagName:'CANVAS',isConnected:true,ownerDocument:doc,
          getBoundingClientRect:()=>({left:2,top:3,width:80,height:40})});
        let context={location:{href:'about:blank'},self:win,top:win,document:doc,performance:{now:()=>now},
          setTimeout:(f,n)=>{const key={};timers.set(key,[f,n]);return key},clearTimeout:key=>timers.delete(key)};
        const fn=vm.runInNewContext('('+source+')',context);
        (async()=>{const owner=fn(element,[80,40]);assert.equal(element.n('pointermove'),0);
          const event={isTrusted:true,target:element,view:win,pointerType:'mouse',isPrimary:true,clientX:10,clientY:12,timeStamp:1001};
          let p=owner.once();assert.equal(element.n('pointermove'),1);element.event('pointermove',{...event,isTrusted:false});
          assert.equal(element.n('pointermove'),1);element.event('pointermove',event);assert.equal(JSON.stringify(await p),'[1.001,8,9]');
          assert.equal(element.n('pointermove'),0);element.event('pointermove',event);assert.equal(element.n('pointermove'),0);
          p=owner.once();now+=66;element.event('pointermove',event);assert.equal(JSON.stringify(await p),'[]');assert.equal(element.n('pointermove'),0);
          p=owner.once();element.event('pointerleave',{});assert.equal(await p,null);assert.equal(owner.clock(),null);
          assert.equal(element.n('pointermove'),0);assert.equal(await owner.once(),null);
          })().catch(e=>{console.error(e);process.exitCode=1});"""
        result=subprocess.run(['node','-e',program],input=json.dumps(source),text=True,capture_output=True,timeout=6)
        self.assertEqual(result.returncode,0,result.stderr)
