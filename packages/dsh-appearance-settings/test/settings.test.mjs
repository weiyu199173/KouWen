import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {runInNewContext} from 'node:vm'
import {DEFAULT_APPEARANCE,DEFAULT_SETTINGS,DEFAULT_CLARIFICATION_SPEECH,appearanceValue,appearanceConfig,createAppearanceSource,createClarificationSpeechSource} from '../appearance.mjs'

test('only the exact existing visual defaults/ranges, never privileged fields',()=>{
  assert.deepEqual(DEFAULT_APPEARANCE,{translucency:85,intensity:100,reduce:false,follow:true})
  assert.deepEqual(appearanceValue({...DEFAULT_APPEARANCE,translucency:0,intensity:145}),{translucency:0,intensity:145,reduce:false,follow:true})
  for(const extra of [{mic:true},{allowControl:true},{translucency:-1},{intensity:146},{intensity:1.5},{reduce:1},{follow:'yes'}])
    assert.equal(appearanceValue({...DEFAULT_APPEARANCE,...extra}),null)
  const partial={...DEFAULT_APPEARANCE};delete partial.follow
  assert.equal(appearanceValue(partial),null)
})

test('official schema has four appearance scalars and five separate speech preferences, never permission',()=>{
  // Schema builder substitute: does not claim a real Schemastery install.
  const chain=type=>{
    const state={type}
    return {state,min(n){state.min=n;return this},max(n){state.max=n;return this},
      default(x){state.default=x;return this},volatile(){state.volatile=true;return this}}
  }
  const schema=appearanceConfig({natural:()=>chain('natural'),boolean:()=>chain('boolean'),
    const:value=>({state:{type:'const',value}}),union:values=>{const a=chain('union');a.state.values=values.map(v=>v.state.value);return a},
    object:fields=>Object.fromEntries(Object.entries(fields).map(([k,v])=>[k,v.state]))})
  assert.deepEqual(schema,{
    translucency:{type:'natural',min:0,max:100,default:85,volatile:true},
    intensity:{type:'natural',min:35,max:145,default:100,volatile:true},
    reduce:{type:'boolean',default:false,volatile:true},
    follow:{type:'boolean',default:true,volatile:true},
    clarificationReadAloud:{type:'boolean',default:true,volatile:true},
    clarificationVoice:{type:'union',values:['tide','stella'],default:'tide',volatile:true},
    clarificationMode:{type:'union',values:['system','cloud','off'],default:'system',volatile:true},
    systemSpeechVoice:{type:'union',values:['default','male1','female1'],default:'default',volatile:true},
    systemSpeechRate:{type:'natural',min:0,max:100,default:50,volatile:true},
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
  let snap={status:'ready',writable:true,revision:7,value:{...DEFAULT_SETTINGS},base:{...DEFAULT_SETTINGS}},writes=[]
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
  assert.equal(await saveAppearance({...DEFAULT_SETTINGS,mic:true},7),false)
  assert.equal(await saveAppearance({...DEFAULT_SETTINGS},6),false)
  assert.equal(f.writes.length,0)
  assert.equal(await saveAppearance({...DEFAULT_SETTINGS,intensity:110},7),true)
  assert.deepEqual(toPlain(f.writes[0]),{ops:[
    {op:'set',path:['translucency'],value:85},{op:'set',path:['intensity'],value:110},
    {op:'set',path:['reduce'],value:false},{op:'set',path:['follow'],value:true},
    {op:'set',path:['clarificationReadAloud'],value:true},{op:'set',path:['clarificationVoice'],value:'tide'},
    {op:'set',path:['clarificationMode'],value:'system'},{op:'set',path:['systemSpeechVoice'],value:'default'},
    {op:'set',path:['systemSpeechRate'],value:50}],revision:7})
  f.answer(false);assert.equal(await resetAppearance(8),false)
  assert.deepEqual(toPlain(f.writes[1]),{ops:Object.keys(DEFAULT_SETTINGS).map(k=>({op:'unset',path:[k]})),revision:8})
  f.replace({status:'unavailable',writable:false,revision:8,value:undefined})
  assert.equal(await resetAppearance(8),false)
  assert.equal(f.writes.length,2)
})

test('component owns ordinary appearance and clarification preferences; no inactive permission placeholders',()=>{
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
    ['kouwen-translucency',0,100,5],['kouwen-intensity',35,145,5],['kouwen-systemSpeechRate',0,100,5]])
  assert.equal(nodes.filter(n=>n.tag?.name==='Switch').length,2)
  assert.deepEqual(nodes.filter(n=>n.tag==='select').map(n=>[n.props.id,n.props.value]),[['kouwen-clarificationMode','system'],['kouwen-systemSpeechVoice','default']])
  assert.equal(f.writes.length,0)
})


test('accepted mutation without the exact current nine-value readback is unconfirmed',async()=>{
  const f=fixture(),{saveAppearance,resetAppearance}=f.registration.options.inject()
  const target={...DEFAULT_SETTINGS,intensity:110}
  f.readback(false)
  assert.equal(await saveAppearance(target,7),false)
  assert.equal(f.writes.length,1)
  // The inherited reset target is from the actual official form, not
  // hard-coded defaults or the preceding unconfirmed draft.
  const base={...DEFAULT_SETTINGS,translucency:10}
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


test('clarification voice and enablement are independent of the exact four native values',async()=>{
  let value={...DEFAULT_SETTINGS},events=0
  const config=Object.fromEntries(Object.keys(value).map(k=>[k,{get:()=>value[k]}]))
  const visual=createAppearanceSource(config),voice=createClarificationSpeechSource(config)
  assert.deepEqual(voice.view.getSnapshot(),{revision:1,value:DEFAULT_CLARIFICATION_SPEECH})
  voice.view.subscribe(()=>events++)
  value={...value,clarificationVoice:'stella'};voice.refresh();visual.refresh()
  assert.deepEqual(voice.view.getSnapshot(),{revision:2,value:{...DEFAULT_CLARIFICATION_SPEECH,voice:'stella'}})
  assert.deepEqual(visual.view.getSnapshot(),{revision:1,value:DEFAULT_APPEARANCE})
  value={...value,clarificationReadAloud:false};voice.refresh()
  assert.deepEqual(voice.view.getSnapshot(),{revision:3,value:{...DEFAULT_CLARIFICATION_SPEECH,enabled:false,voice:'stella',mode:'off'}})
  value={...value,clarificationVoice:'invalid'};voice.refresh();assert.equal(voice.view.getSnapshot(),null)
  assert.equal(events,3)
  voice.close();value={...DEFAULT_SETTINGS};voice.refresh();assert.equal(voice.view.getSnapshot(),null)
  const f=fixture(),{saveAppearance}=f.registration.options.inject()
  assert.equal(await saveAppearance({...DEFAULT_SETTINGS,clarificationVoice:'invalid'},7),false)
  assert.equal(await saveAppearance({...DEFAULT_SETTINGS,clarificationVoice:'stella',clarificationReadAloud:false},7),true)
  assert.equal(await saveAppearance(DEFAULT_SETTINGS,7),false)
  assert.equal(f.writes.length,1)
  assert.deepEqual(toPlain(f.form.getSnapshot().value),{...DEFAULT_SETTINGS,clarificationVoice:'stella',clarificationReadAloud:false})
})

test('legacy enabled defaults system, disabled stays off and only explicit cloud activates cloud',()=>{
  let value={clarificationReadAloud:true,clarificationVoice:'stella'}
  const config=Object.fromEntries(Object.keys(value).map(k=>[k,{get:()=>value[k]}]))
  const source=createClarificationSpeechSource(config)
  assert.equal(source.view.getSnapshot().value.mode,'system')
  value.clarificationReadAloud=false;source.refresh();assert.equal(source.view.getSnapshot().value.mode,'off')
  value.clarificationReadAloud=true;config.clarificationMode={get:()=>value.mode};value.mode='cloud';source.refresh()
  assert.equal(source.view.getSnapshot().value.mode,'cloud')
  value.mode='system';config.systemSpeechRate={get:()=>70};config.systemSpeechVoice={get:()=>'female1'};source.refresh()
  assert.deepEqual(source.view.getSnapshot().value,{enabled:true,voice:'stella',mode:'system',systemVoice:'female1',rate:40})
  source.close()
})
