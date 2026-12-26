// Existing official Settings slot + ConfigForms. No extra window, routes,
// model invocation, profile file access, memory, or direct persistence.
window.__ModuleLoader__.load({
  id:'@kouwen/dsh-personality',
  factory:require=>{
    const React=require('react'),h=React.createElement
    const {Button}=require('@deepseek-ai/dsh-client-ui-primitives/client')
    const NS='kouwen-personality'
    const fields=['enabled','assistantName','userAddress','style']
    const styles={natural:'自然',concise:'简洁',warm:'温和',formal:'专业'}
    const NAME=/^[\p{L}\p{N}][\p{L}\p{N}\p{M} .·’'_-]{0,23}(?![\s\S])/u
    const ADDRESS=/^(?:[\p{L}\p{N}][\p{L}\p{N}\p{M} .·’'_-]{0,23})?(?![\s\S])/u
    const valid=v=>v&&typeof v==='object'&&!Array.isArray(v)&&Object.keys(v).length===4&&fields.every(k=>Object.hasOwn(v,k))&&
      typeof v.enabled==='boolean'&&typeof v.assistantName==='string'&&NAME.test(v.assistantName)&&
      typeof v.userAddress==='string'&&ADDRESS.test(v.userAddress)&&typeof v.style==='string'&&Object.hasOwn(styles,v.style)
    const ready=s=>s?.status==='ready'&&s.writable===true&&Number.isSafeInteger(s.revision)&&s.revision>=0&&valid(s.value)
    const same=(a,b)=>valid(a)&&valid(b)&&fields.every(k=>a[k]===b[k])
    const copy=v=>Object.fromEntries(fields.map(k=>[k,v[k]]))
    const actions=form=>Object.freeze({async save(value,revision){
      const s=form.getSnapshot()
      if(!ready(s)||s.revision!==revision||!valid(value))return false
      const expected=copy(value)
      try{
        const result=await form.mutate(fields.map(k=>({op:'set',path:[k],value:expected[k]})),revision)
        const observed=form.getSnapshot()
        return result===true&&observed?.status==='ready'&&observed.revision>=revision&&same(observed.value,expected)
      }catch{return false}
    }})
    function Page(props){
      const s=props.usePersonality(v=>v),[draft,setDraft]=React.useState(null)
      const [busy,setBusy]=React.useState(false),[notice,setNotice]=React.useState('')
      const selected=draft?.value??(valid(s?.value)?s.value:null)
      const stale=draft!==null&&draft.revision!==s?.revision
      const editable=ready(s)&&!busy&&!stale
      const trusted=e=>e?.nativeEvent?.isTrusted===true
      const edit=(key,value)=>{if(editable&&selected){setDraft({revision:s.revision,value:{...selected,[key]:value}});setNotice('')}}
      const save=async()=>{if(!editable||!draft||!valid(draft.value))return;setBusy(true)
        try{if(await props.savePersonality(draft.value,draft.revision)){setDraft(null);setNotice('已核对保存。下一次叩问委托生效。')}
          else setNotice('保存未确认，请核对最新设置。')}finally{setBusy(false)}}
      const row=(id,label,control)=>h('div',{key:id,style:{display:'flex',gap:16,justifyContent:'space-between',alignItems:'center',padding:'10px 0'}},h('label',{htmlFor:NS+'-'+id},label),control)
      const text=(key)=>h('input',{type:'text',id:NS+'-'+key,value:selected?.[key]??'',maxLength:24,disabled:!editable,onChange:e=>{if(trusted(e))edit(key,e.currentTarget.value)}})
      return h('section',{style:{display:'flex',flexDirection:'column',gap:12,padding:'8px 0',color:'var(--dsw-alias-label-primary)'}},
        h('h2',null,'叩问人格'),
        h('p',null,'仅应用于叩问委托；这些明确设置的名称、称呼及风格会发给原官当前所选模型。不会读取或自动发送旧记忆，也不会修改原官模型、工具或权限。'),
        row('enabled','使用叩问身份',h('input',{type:'checkbox',id:NS+'-enabled',checked:selected?.enabled??false,disabled:!editable,onChange:e=>{if(trusted(e))edit('enabled',e.currentTarget.checked)}})),
        row('assistantName','助手名称',text('assistantName')),
        row('userAddress','希望如何称呼你（可留空）',text('userAddress')),
        row('style','交流风格',h('select',{id:NS+'-style',value:selected?.style??'natural',disabled:!editable,onChange:e=>{if(trusted(e))edit('style',e.currentTarget.value)}},
          Object.entries(styles).map(([value,label])=>h('option',{key:value,value},label)))),
        h('div',{style:{display:'flex',gap:8}},
          h(Button,{variant:'primary',disabled:!editable||!draft||!valid(draft.value),onClick:e=>{if(trusted(e))void save()}},'保存'),
          draft&&h(Button,{disabled:busy,onClick:e=>{if(trusted(e)){setDraft(null);setNotice('')}}},'放弃修改')),
        h('p',{role:'status'},stale?'设置已变化，请放弃旧修改并核对最新值。':!ready(s)?'设置未就绪或只读。':draft&&!valid(draft.value)?'名称或称呼含有不支持的字符，请使用简短文字。':notice))
    }
    const module={exports:{}},exports=module.exports
    Object.defineProperty(exports,Symbol.toStringTag,{value:'Module'})
    exports.name='kouwen-personality-settings'
    exports.inject=['slots','configForms']
    exports.apply=function(ctx){
      const form=ctx.configForms.get(NS),a=actions(form)
      ctx.effect(()=>ctx.configForms.whileServed([NS],()=>ctx.slots.inject('settings.section',()=>ctx.slots.register({
        name:'settings.section',id:NS,order:22,label:()=> '叩问人格',
        inject:()=>({hooks:{personality:form},savePersonality:a.save})
      },Page))))
    }
    return module.exports
  }
})
