import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
import {DEFAULT_APPEARANCE,appearanceValue,appearanceConfig,createAppearanceSource} from '../appearance.mjs'

test('only the exact existing visual defaults/ranges, never privileged fields',()=>{
  assert.deepEqual(DEFAULT_APPEARANCE,{translucency:85,intensity:100,reduce:false,follow:true,size:100,flow:100,range:100,rate:100})
  assert.deepEqual(appearanceValue({...DEFAULT_APPEARANCE,translucency:0,intensity:145}),{...DEFAULT_APPEARANCE,translucency:0,intensity:145})
  for(const extra of [{mic:true},{allowControl:true},{translucency:-1},{intensity:146},{intensity:1.5},{reduce:1},{follow:'yes'},{size:136},{flow:351},{range:-1},{rate:151}])
    assert.equal(appearanceValue({...DEFAULT_APPEARANCE,...extra}),null)
  assert.deepEqual(appearanceValue({translucency:85,intensity:100,reduce:false,follow:true}),DEFAULT_APPEARANCE)
  assert.equal(appearanceValue({...DEFAULT_APPEARANCE,flow:0}).flow,0)
  const partial={...DEFAULT_APPEARANCE};delete partial.follow
  assert.equal(appearanceValue(partial),null)
})

test('official schema shape has only eight visual scalars, never automatic permission',()=>{
  // Schema builder substitute: does not claim a real Schemastery install.
  const chain=type=>{
    const state={type}
    return {state,min(n){state.min=n;return this},max(n){state.max=n;return this},
      default(x){state.default=x;return this},volatile(){state.volatile=true;return this}}
  }
  const schema=appearanceConfig({natural:()=>chain('natural'),boolean:()=>chain('boolean'),
    object:fields=>Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.state]))})
  assert.deepEqual(schema,{
    translucency:{type:'natural',min:0,max:100,default:85,volatile:true},
    intensity:{type:'natural',min:35,max:145,default:100,volatile:true},
    reduce:{type:'boolean',default:false,volatile:true},
    follow:{type:'boolean',default:true,volatile:true},
    size:{type:'natural',min:65,max:135,default:100,volatile:true},
    flow:{type:'natural',min:0,max:350,default:100,volatile:true},
    range:{type:'natural',min:0,max:180,default:100,volatile:true},
    rate:{type:'natural',min:50,max:150,default:100,volatile:true},
  })
})
test('read-only accepted visual projection drops invalid and retires without old state',()=>{
  let value={...DEFAULT_APPEARANCE},count=0
  const config=Object.fromEntries(Object.keys(value).map(k=>[k,{get:()=>value[k]}]))
  const s=createAppearanceSource(config)
  assert.deepEqual(s.view.getSnapshot(),{revision:1,value:DEFAULT_APPEARANCE})
  s.view.subscribe(()=>count++)
  s.refresh();assert.equal(count,0)
  value={...value,intensity:90};s.refresh()
  assert.equal(s.view.getSnapshot().value.intensity,90);assert.equal(s.view.getSnapshot().revision,2)
  value={...value,intensity:999};s.refresh()
  assert.equal(s.view.getSnapshot(),null);assert.equal(count,2)
  s.close();value={...DEFAULT_APPEARANCE};s.refresh();assert.equal(s.view.getSnapshot(),null)
})

function fixture(served=true){
  let module,registration,namespace,disposed=0,reads=0
  const code=readFileSync(new URL('../client.js',import.meta.url),'utf8')
  runInNewContext(code,{window:{__ModuleLoader__:{load:m=>{module=m}}}})
  assert.equal(module.id,'@kouwen/dsh-appearance-settings')
  const Switch=()=>null,Button=()=>null
  const fakeReact={createElement:(tag,props,...children)=>({tag,props,children}),useState:value=>[value,()=>{}]}
  const client=module.factory(name=>{
    if(name==='react')return fakeReact
    if(name==='@deepseek-ai/dsh-client-ui-primitives/client')return {Switch,Button}
    throw Error('unexpected module')
  })
  let snap={status:'ready',writable:true,revision:7,value:{...DEFAULT_APPEARANCE},base:{...DEFAULT_APPEARANCE}},writes=[]
  let answer=true,readback=true
  // Ordinary fixture approximates the shared official form; actual public
  // ConfigForms and Settings Host are also exercised by the alpha1 test.
  const form={getSnapshot:()=>snap,mutate:async(ops,revision)=>{
    writes.push({ops,revision})
    if(answer&&readback){const value={...snap.value};for(const op of ops)value[op.path[0]]=op.op==='set'?op.value:snap.base[op.path[0]];
      snap={...snap,value,revision:snap.revision+1}}
    return answer
  }}
  const ctx={
    configForms:{get(ns){namespace=ns;reads++;return form},whileServed(names,register){
      assert.deepEqual(Array.from(names),['kouwen-appearance'])
      return served?register():()=>{}
    }},
    effect(register){this.dispose=register()},
    slots:{inject(slot,fn){assert.equal(slot,'settings.section');return fn()},register(options,Page){registration={options,Page};return()=>{disposed++}}}
  }
  client.apply(ctx)
  return {ctx,client,registration,namespace,disposed:()=>disposed,writes,reads,
    form,replace(s){snap=s},answer(a){answer=a},readback(a){readback=a}}
}
const toPlain=x=>JSON.parse(JSON.stringify(x))

test('actual client bundle registration uses exact original settings slot/order, only while served',()=>{
  const f=fixture()
  assert.deepEqual(Array.from(f.client.inject),['slots','configForms'])
  assert.equal(f.namespace,'kouwen-appearance')
  assert.equal(f.registration.options.name,'settings.section')
  assert.equal(f.registration.options.id,'kouwen')
  assert.equal(f.registration.options.order,21)
  assert.equal(f.registration.options.label(),'叩问')
  assert.equal(f.writes.length,0)
  assert.equal(f.registration.options.inject().hooks.appearance,f.form)
  f.ctx.dispose();assert.equal(f.disposed(),1)
  assert.equal(fixture(false).registration,undefined)
})
test('only exact appearance namespace field writes with current official revision and accepted result',async()=>{
  const f=fixture(),{saveAppearance,resetAppearance}=f.registration.options.inject()
  assert.equal(await saveAppearance({...DEFAULT_APPEARANCE,mic:true},7),false)
  assert.equal(await saveAppearance({...DEFAULT_APPEARANCE},6),false)
  assert.equal(f.writes.length,0)
  assert.equal(await saveAppearance({...DEFAULT_APPEARANCE,intensity:110},7),true)
  assert.deepEqual(toPlain(f.writes[0]),{ops:[
    {op:'set',path:['translucency'],value:85},{op:'set',path:['intensity'],value:110},
    {op:'set',path:['reduce'],value:false},{op:'set',path:['follow'],value:true},...['size','flow','range','rate'].map(k=>({op:'set',path:[k],value:100}))],revision:7})
  f.answer(false);assert.equal(await resetAppearance(8),false)
  assert.deepEqual(toPlain(f.writes[1]),{ops:Object.keys(DEFAULT_APPEARANCE).map(k=>({op:'unset',path:[k]})),revision:8})
  f.replace({status:'unavailable',writable:false,revision:8,value:undefined})
  assert.equal(await resetAppearance(8),false)
  assert.equal(f.writes.length,2)
})

test('component owns ordinary appearance only; no inactive permission placeholders',()=>{
  const f=fixture(),page=f.registration.Page
  const tree=page({useAppearance:fn=>fn(f.form.getSnapshot()),...f.registration.options.inject()})
  const nodes=[];const strings=[]
  function visit(node){if(Array.isArray(node)){node.forEach(visit);return}
    if(typeof node==='string'){strings.push(node);return}
    if(node&&typeof node==='object'&&Object.hasOwn(node,'tag')){nodes.push(node);visit(node.children)}}
  visit(tree)
  assert(strings.includes('叩问')&&strings.includes('浮球外观'))
  assert(!strings.includes('语音交互')&&!strings.includes('电脑操控'))
  assert.deepEqual(nodes.filter(n=>n.tag==='input').map(n=>[n.props.id,n.props.min,n.props.max,n.props.step]),[
    ['kouwen-size',65,135,5],['kouwen-intensity',35,145,5],['kouwen-translucency',0,100,5]])
  assert.equal(nodes.filter(n=>n.tag?.name==='Switch').length,2)
  assert.equal(f.writes.length,0)
})


test('accepted mutation without the exact current visual-value readback is unconfirmed',async()=>{
  const f=fixture(),{saveAppearance,resetAppearance}=f.registration.options.inject()
  const target={...DEFAULT_APPEARANCE,intensity:110}
  f.readback(false)
  assert.equal(await saveAppearance(target,7),false)
  assert.equal(f.writes.length,1)
  // The inherited reset target is from the actual official form, not
  // hard-coded defaults or the preceding unconfirmed draft.
  const base={...DEFAULT_APPEARANCE,translucency:10}
  f.replace({status:'ready',writable:true,revision:9,value:target,base})
  assert.equal(await resetAppearance(9),false)
  f.readback(true)
  assert.equal(await resetAppearance(9),true)
  assert.deepEqual(toPlain(f.form.getSnapshot().value),base)
  const writes=f.writes.length
  f.replace({status:'ready',writable:true,revision:11,value:target,base:null})
  assert.equal(await resetAppearance(11),false)
  assert.equal(f.writes.length,writes)
})

test('motion lab saves all preview settings to the actual official appearance form',async()=>{
  const f=fixture(),page=f.registration.Page,tree=page({useAppearance:fn=>fn(f.form.getSnapshot()),...f.registration.options.inject()});
  const studio=tree.children.find(n=>n?.tag?.name==='MotionStudio');assert.ok(studio);
  assert.equal(await studio.props.apply({size:125,flow:220,range:150,rate:150,intensity:130,reduce:false}),true);
  assert.deepEqual(toPlain(f.form.getSnapshot().value),{...DEFAULT_APPEARANCE,size:125,flow:220,range:150,rate:150,intensity:130});
})
