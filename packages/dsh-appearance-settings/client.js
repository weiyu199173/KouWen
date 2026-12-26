// Official client bundle registration shape (same built loader API used by
// DSH). No separate iframe/window, no task/model, no direct remote settings
// namespace beyond the plugin's own configForms handle.
window.__ModuleLoader__.load({
  id:"@kouwen/dsh-appearance-settings",
  factory: (require) => {
    const React=require("react")
    const {Switch,Button}=require("@deepseek-ai/dsh-client-ui-primitives/client")
    const h=React.createElement
    const NS="kouwen-appearance"
    const defaults=Object.freeze({translucency:85,intensity:100,reduce:false,follow:true,clarificationReadAloud:true,clarificationVoice:"tide"})
    const fields=Object.keys(defaults)
    const valid=v=>v!==null&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).length===fields.length&&
      fields.every(k=>Object.hasOwn(v,k))&&Number.isSafeInteger(v.translucency)&&v.translucency>=0&&v.translucency<=100&&
      Number.isSafeInteger(v.intensity)&&v.intensity>=35&&v.intensity<=145&&typeof v.reduce==="boolean"&&typeof v.follow==="boolean"&&typeof v.clarificationReadAloud==="boolean"&&["tide","stella"].includes(v.clarificationVoice)
    const ready=s=>s?.status==="ready"&&s.writable===true&&Number.isSafeInteger(s.revision)&&s.revision>=0&&valid(s.value)
    // Official acceptance is not necessarily the latest accepted value:
    // another editor can change this shared namespace before the response
    // arrives. Confirm the exact current readback, never a rejected/stale
    // write or a claim that the separate native window already changed.
    const same=(a,b)=>valid(a)&&valid(b)&&fields.every(k=>a[k]===b[k])
    const valueCopy=value=>Object.fromEntries(fields.map(k=>[k,value[k]]))
    const confirmed=(form,expected,revision)=>{
      const s=form.getSnapshot()
      return s?.status==="ready"&&Number.isSafeInteger(s.revision)&&s.revision>=revision&&same(s.value,expected)
    }
    // Explicit Save / Reset with an exact revision and only our own fields.
    const actions=form=>Object.freeze({
      async save(value,revision){
        if(!valid(value))return false
        const s=form.getSnapshot()
        if(!ready(s)||revision!==s.revision)return false
        const expected=valueCopy(value)
        try{return await form.mutate(fields.map(k=>({op:"set",path:[k],value:expected[k]})),revision)===true&&
          confirmed(form,expected,revision)}catch{return false}
      },
      async reset(revision){
        const s=form.getSnapshot()
        if(!ready(s)||revision!==s.revision||!valid(s.base))return false
        const inherited=valueCopy(s.base)
        try{return await form.mutate(fields.map(k=>({op:"unset",path:[k]})),revision)===true&&
          confirmed(form,inherited,revision)}catch{return false}
      }
    })
    // Reuse the official palette/card typography and native controls.
    const sectionStyle={display:"flex",flexDirection:"column",gap:24,minWidth:0,padding:"8px 0",color:"var(--dsw-alias-label-primary)"}
    const cardStyle={padding:"0 16px",border:"0.5px solid var(--dsw-alias-settings-card-stroke)",borderRadius:"var(--dsw-radius-xl)",background:"var(--dsw-alias-settings-card-fill)"}
    const rowStyle={display:"flex",alignItems:"center",justifyContent:"space-between",gap:20,padding:"14px 0",borderBottom:"0.5px solid var(--dsw-alias-border-l2)"}
    const titleStyle={fontSize:18,lineHeight:"28px",fontWeight:500,margin:0}
    const subtitleStyle={fontSize:13,lineHeight:"22px",fontWeight:500,margin:"0 0 10px"}
    const descriptionStyle={fontSize:12,marginTop:4,color:"var(--dsw-alias-label-secondary)"}
    function Page(props){
      const snapshot=props.useAppearance(value=>value)
      const [draft,setDraft]=React.useState(null)
      const [busy,setBusy]=React.useState(false)
      const [notice,setNotice]=React.useState("")
      const revision=snapshot?.revision
      const accepted=valid(snapshot?.value)?snapshot.value:null
      const selected=draft?.value??accepted
      const enabled=ready(snapshot)&&!busy
      const stale=draft!==null&&draft.revision!==revision
      const unavailable=snapshot?.status==="unavailable"?"当前外观设置不可用，暂不写入。":
        !accepted||snapshot?.status!=="ready"?"正在读取正式设置。":
        !snapshot.writable?"当前外观设置只读。":""
      const edit=(key,value)=>{
        if(!enabled||!selected||stale)return
        setDraft({revision,value:{...selected,[key]:value}});setNotice("")
      }
      const save=async(reset)=>{
        if(!enabled||stale||!reset&&draft===null)return
        setBusy(true);setNotice("")
        try{
          const result=reset?await props.resetAppearance(revision):await props.saveAppearance(draft.value,draft.revision)
          if(result===true){setDraft(null);setNotice(reset?"已核对恢复的默认偏好。":"已核对保存的偏好。")}
          else setNotice("保存未确认，请核对最新设置后再尝试。")
        }catch{setNotice("保存未确认，请核对最新设置后再尝试。")}finally{setBusy(false)}
      }
      const group=(id,label,children)=>h("section",{key:id},h("h3",{style:subtitleStyle},label),h("div",{style:cardStyle},children))
      const row=(id,label,detail,control,last=false)=>h("div",{key:id,style:last?{...rowStyle,borderBottom:"none"}:rowStyle},
        h("div",{style:{minWidth:0}},["translucency","intensity","clarificationVoice"].includes(id)?h("label",{htmlFor:"kouwen-"+id},label):h("span",null,label),h("div",{id:"kouwen-"+id+"-hint",style:descriptionStyle},detail)),control)
      const slider=(key,min,max)=>h("div",{style:{display:"flex",gap:10,alignItems:"center"}},
        h("input",{id:"kouwen-"+key,type:"range",min,max,step:5,value:selected?.[key]??defaults[key],disabled:!enabled||stale,
          onChange:e=>{if(e.nativeEvent.isTrusted)edit(key,e.currentTarget.valueAsNumber)}}),
        h("output",{style:{minWidth:42,textAlign:"right"}},String(selected?.[key]??defaults[key])+"%"))
      const toggle=(key,label)=>h(Switch,{label,describedBy:"kouwen-"+key+"-hint",checked:selected?.[key]??defaults[key],disabled:!enabled||stale,
        onChange:value=>edit(key,value)})
      return h("div",{style:sectionStyle},
        h("h2",{style:titleStyle},"叩问"),
        group("appearance","浮球外观",[
          row("translucency","珍珠玻璃透明度","调整原浮球面板的透明度。系统高对比度与减少透明度优先。",slider("translucency",0,100)),
          row("intensity","吸积盘亮度","调整原黑洞光带与粒子的亮度。",slider("intensity",35,145)),
          row("reduce","减少动效","减少动画和表情过渡，系统减少动效优先。",toggle("reduce","减少动效")),
          row("follow","靠近跟随","仅原助手窗口内的轻微视觉跟随。",toggle("follow","靠近跟随"),true)
        ]),
        group("voice","叩问朗读",[
          row("clarificationReadAloud","自动朗读需要应答的追问","仅原叩问的已确认问题；已授权且官方朗读插件和模型服务可用时才朗读。关闭立即停止。",toggle("clarificationReadAloud","自动朗读短追问")),
          row("clarificationVoice","朗读音色","叩问独立音色，下一次朗读生效，不修改 DSH 其他会话的音色。",
            h("select",{id:"kouwen-clarificationVoice",value:selected?.clarificationVoice??defaults.clarificationVoice,
              disabled:!enabled||stale,onChange:e=>{if(e.nativeEvent.isTrusted&&["tide","stella"].includes(e.target.value))edit("clarificationVoice",e.target.value)}},
              h("option",{value:"tide"},"暗潮（Tide）"),h("option",{value:"stella"},"Stella")),true)
        ]),
        h("div",{style:{display:"flex",gap:8,flexWrap:"wrap",alignItems:"center"}},
          h(Button,{variant:"primary",disabled:!enabled||stale||draft===null,onClick:e=>{if(e.nativeEvent?.isTrusted)void save(false)}},"保存"),
          h(Button,{variant:"outline",disabled:!enabled||stale||!valid(snapshot?.base),onClick:e=>{if(e.nativeEvent?.isTrusted)void save(true)}},"恢复默认"),
          draft!==null&&h(Button,{disabled:busy,onClick:e=>{if(e.nativeEvent?.isTrusted)setDraft(null)}},"放弃修改")),
        h("p",{role:"status",style:descriptionStyle},stale?"设置已变化，请放弃旧修改并核对最新值。":unavailable||notice),
        h("p",{style:descriptionStyle},"此页保存叩问外观与朗读偏好，不授予麦克风或电脑操作权限；朗读仍须正式入口授权及真实官服务可用。")
      )
    }
    const module={exports:{}},exports=module.exports
    Object.defineProperty(exports,Symbol.toStringTag,{value:"Module"})
    exports.name="kouwen-appearance-settings"
    exports.inject=["slots","configForms"]
    exports.apply=function(ctx){
        const form=ctx.configForms.get(NS)
        const a=actions(form)
        ctx.effect(()=>ctx.configForms.whileServed([NS],()=>ctx.slots.inject("settings.section",()=>ctx.slots.register({
          name:"settings.section",id:"kouwen",order:21,label:()=>"叩问",
          inject:()=>({hooks:{appearance:form},saveAppearance:a.save,resetAppearance:a.reset})
        },Page))))
    }
    return module.exports
  }
})
