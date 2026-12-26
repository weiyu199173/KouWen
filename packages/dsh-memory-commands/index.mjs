// Independent owner opt-in official DSH human command. No model tools,
// second session, network server, automatic note import or profile creation.
import {spawn} from 'node:child_process'
import {lstatSync,realpathSync} from 'node:fs'
import {basename,isAbsolute,join} from 'node:path'

export const name='kouwen-memory-commands'
export const inject=['commands']
const HELP='用法：/memory 记住：内容；查找：关键词；查找并显示：关键词；显示第N条；把第N条记忆改成：内容；忘记第N条。'
const PRIVATE='仅本机原叩问明确记忆；显示正文会保留在当前官本地会话日志（历史记录），不送模型；若以后共享该会话，历史显示随官的权限策略。忘记原记忆不会删除此前对话记录。'
const MAX_ID=999999999

function proof(file){
  if(typeof file!=='string'||!isAbsolute(file)||basename(file)!=='state.sqlite3'||realpathSync(file)!==file)return null
  if(process.platform!=='linux'||typeof process.getuid!=='function')return null
  const parent=lstatSync(join(file,'..'),{bigint:true}),s=lstatSync(file,{bigint:true}),uid=BigInt(process.getuid())
  if(!parent.isDirectory()||!s.isFile()||parent.uid!==uid||s.uid!==uid||
    (parent.mode&0o77n)!==0n||(s.mode&0o77n)!==0n||s.nlink!==1n)return null
  return [String(s.dev),String(s.ino)]
}

const same=(a,b)=>Array.isArray(a)&&Array.isArray(b)&&a.length===2&&b.length===2&&a[0]===b[0]&&a[1]===b[1]
const idOk=id=>Number.isSafeInteger(id)&&id>0&&id<=MAX_ID
const fixed=(kind,text)=>({kind,text})
const unknown=()=>fixed('error','本机记忆操作状态未确认；请先查找核对，不会自动重试。')
const noProfile=()=>fixed('error','原本机记忆档案不可用或已改变；未切换档案。')

function parse(raw,normal=false){
  if(typeof raw!=='string'||Buffer.byteLength(raw)>65024||raw.includes('\0'))return null
  const s=raw.trim()
  let m
  if(normal){
    if((m=/^更正匹配[：:]\s*(.+)$/u.exec(s))){
      try{
        const a=JSON.parse(m[1])
        if(a&&Object.keys(a).length===2&&typeof a.query==='string'&&typeof a.body==='string'&&a.query&&a.body)
          return {op:'correct_match',query:a.query,body:a.body}
      }catch{}
      return null
    }
    if((m=/^忘记匹配[：:]\s*(.+)$/u.exec(s)))return {op:'forget_match',query:m[1].trim()}
    if((m=/^更正最近核对[：:]\s*(.+)$/u.exec(s)))return {op:'correct_recent',body:m[1].trim()}
    if(s==='忘记最近核对')return {op:'forget_recent'}
  }
  if((m=/^记住[：:]\s*([\s\S]+)$/u.exec(s)))return {op:'remember',body:m[1].trim()}
  if((m=/^(查找并显示|查找)[：:]\s*([\s\S]+)$/u.exec(s)))return {op:'find',query:m[2].trim(),reveal:m[1]==='查找并显示'}
  if((m=/^显示第\s*([1-9][0-9]{0,8})\s*条$/u.exec(s)))return {op:'show',id:Number(m[1])}
  if((m=/^把第\s*([1-9][0-9]{0,8})\s*条记忆改成[：:]\s*([\s\S]+)$/u.exec(s)))return {op:'correct',id:Number(m[1]),body:m[2].trim()}
  if((m=/^忘记第\s*([1-9][0-9]{0,8})\s*条$/u.exec(s)))return {op:'forget',id:Number(m[1])}
  return null
}

function boundedFact(f,ids){
  if(!f||Object.getPrototypeOf(f)!==Object.prototype||!idOk(f.id)||ids.length!==1||f.id!==ids[0]||
    typeof f.text!=='string'||Buffer.byteLength(JSON.stringify(f.text))>65024||typeof f.truncated!=='boolean'||
    ![null,'explicit_local_save','explicit_local_correction'].includes(f.source))return null
  // The note is user data, not a command, schema or model instruction.
  const text=f.text.replace(/[\u0000-\u0008\u000B-\u001F\u007F\u202A-\u202E\u2066-\u2069]/gu,'�')
  const source=f.source==='explicit_local_save'?'明确本机保存':f.source==='explicit_local_correction'?'明确本机更正':'来源未知'
  return '第'+f.id+'条（'+source+'）：\n'+text+(f.truncated?'\n（内容超过当前本机传输容量，仅显示开头；原记忆未截断。）':'')
}

function validRead(r){
  return r&&['found','missing'].includes(r.status)&&Array.isArray(r.ids)&&r.ids.length<=5&&
    r.ids.every(idOk)&&new Set(r.ids).size===r.ids.length&&Number.isSafeInteger(r.matches)&&
    r.matches>=0&&r.ids.length===Math.min(r.matches,5)&&
    r.status===(r.matches===0?'missing':'found')&&Array.isArray(r.stamp)&&r.stamp.length===2&&
    Number.isSafeInteger(r.stamp[0])&&r.stamp[0]>=0&&typeof r.stamp[1]==='string'&&/^[a-f0-9]{64}$/.test(r.stamp[1])
}

export function createAccess({profile,repo,expectedIdentity}){
  // Explicit owner configuration only. Never discover a user's profile.
  const identity=proof(profile)
  if(!identity||(expectedIdentity!==undefined&&!same(identity,expectedIdentity))||typeof repo!=='string'||!isAbsolute(repo)||realpathSync(repo)!==repo)return null
  const entry=join(repo,'desktop','assistant','official_memory.py')
  if(realpathSync(entry)!==entry||!lstatSync(entry).isFile())return null
  let closed=false,active=null
  const fileCurrent=()=>{try{return same(proof(profile),identity)}catch{return false}}
  async function run(action,signal){
    if(closed||signal?.aborted||!fileCurrent())return {status:'unavailable'}
    if(active)return {status:'busy'}
    // This transport is owned by the exact plugin, not selected by a Session,
    // model, operation argument or received profile/path. Data is stdin only.
    let child
    try{child=spawn('/usr/bin/python3',['-B','-E','-s','-m','desktop.assistant.official_memory'],{
      cwd:repo,env:{PATH:'/usr/bin:/bin',LANG:'C.UTF-8'},stdio:['pipe','pipe','ignore']
    })}catch{return {status:'unavailable'}}
    const request=JSON.stringify({profile,identity,...action})
    const state={child,done:null,cancelled:false}
    active=state
    state.done=new Promise(resolve=>{
      let data=Buffer.alloc(0),finished=false,timer
      const clear=()=>{clearTimeout(timer);signal?.removeEventListener('abort',stop)}
      const settle=result=>{if(finished)return;finished=true;clear();resolve(result)}
      const stop=()=>{state.cancelled=true;try{child.kill('SIGKILL')}catch{}}
      timer=setTimeout(stop,3500);signal?.addEventListener('abort',stop,{once:true})
      if(signal?.aborted)stop()
      child.stdout.on('data',chunk=>{
        if(data.length+chunk.length>65536){stop();return}
        data=Buffer.concat([data,chunk])
      })
      child.on('error',()=>settle({status:'unknown'}))
      child.stdin.on('error',stop)
      child.on('close',(code)=>{
        if(state.cancelled||code!==0||!fileCurrent())return settle({status:'unknown'})
        try{
          const result=JSON.parse(data.toString('utf8'))
          if(!result||typeof result!=='object'||Array.isArray(result)||typeof result.status!=='string')
            return settle({status:'unknown'})
          settle(result)
        }catch{return settle({status:'unknown'})}
      })
      try{child.stdin.end(request,'utf8')}catch{stop()}
    })
    try{return await state.done}
    finally{if(active===state)active=null}
  }
  async function close(){closed=true;if(active){const own=active;own.cancelled=true;try{own.child.kill('SIGKILL')}catch{};await own.done}}
  return Object.freeze({run,close})
}

export function makeHandler(access,authorize,review,{normal=false}={}){
  // A lookup witness belongs to the *exact* receiving Session object, only in
  // RAM. A new session may read the same authorized notes independently, but
  // never spends a previous Session's numbered edit/delete view.
  const views=new WeakMap()
  return async invocation=>{
    const agent=invocation?.agent,session=agent?.session,signal=invocation?.signal
    if(!session||typeof session!=='object'||!signal||signal.aborted||
      !Array.isArray(invocation.attachments)||invocation.attachments.length!==0||
      session.header?.meta?.parentSession!=null||Number(session.header?.meta?.delegationDepth??0)>0)
      return fixed('error','本次命令没有当前独立会话的明确本机入口。')
    // Official alpha1 CommandInvocation does not carry its Remote principal.
    // Only the original trusted owner ingress may grant this exact invocation.
    try{if(typeof authorize!=='function'||await authorize(invocation)!==true||signal.aborted)return fixed('error','本次命令未获当前本人记忆授权。')}catch{return fixed('error','本次命令未获当前本人记忆授权。')}
    let req=parse(invocation.rawInput,normal)
    if(!req)return fixed('error',HELP+' '+PRIVATE)
    const oldView=views.get(session)
    if(normal&&(req.op==='correct_match'||req.op==='forget_match'||req.op==='correct_recent'||req.op==='forget_recent')){
      const recent=req.op.endsWith('_recent')
      const op=req.op.startsWith('correct')?'correct':'forget',body=req.body
      if(recent&&(!oldView||oldView.agent!==agent||oldView.ids.length!==1))
        return fixed('error','当前会话没有唯一的一条刚核对记忆。请说明要更正或忘记的内容。')
      let matched=recent&&oldView.stamp?{id:oldView.ids[0],stamp:oldView.stamp}:null
      if(!matched){
        const query=recent?oldView.savedBody:req.query
        if(typeof query!=='string'||!query)return fixed('error','请明确要更正或忘记的那条记忆。')
        const lookup={op:'find',query,reveal:false}
        let got
        try{got=await access.run(lookup,signal)}catch{return unknown()}
        if(signal.aborted||!got)return unknown()
        try{if(review!==undefined&&review({req:lookup,result:got,invocation,phase:'lookup'})!==true)return unknown()}catch{return unknown()}
        if(got.status==='unknown')return unknown()
        if(!validRead(got))return fixed('error','当前记忆无法核对，未更改。')
        if(got.matches!==1||recent&&got.ids[0]!==oldView.ids[0]){
          views.set(session,{agent,ids:[...got.ids],stamp:[...got.stamp],until:performance.now()+120000})
          return fixed('error',got.matches===0?'没有找到匹配记忆，未更改。':'匹配多条或已改变，请明确是哪条，未更改。')
        }
        matched={id:got.ids[0],stamp:got.stamp}
      }
      views.delete(session)
      req={op,id:matched.id,stamp:matched.stamp,...(op==='correct'?{body}:{})}
    }else if(req.op==='correct'||req.op==='forget'){
      const old=views.get(session)
      views.delete(session)
      if(!old||old.agent!==agent||!old.ids.includes(req.id)||!old.stamp||!normal&&old.until<performance.now())
        return fixed('error',normal?'这条编号没有当前核对依据，请直接说要更正或忘记的内容。':'请先用 /memory 查找：关键词 核对本会话的记忆编号，再明确更正或忘记。')
      req.stamp=old.stamp
    }else views.delete(session)
    let r
    try{r=await access.run(req,signal)}catch{return unknown()}
    if(signal.aborted||!r)return unknown()
    try{if(review!==undefined&&review({req,result:r,invocation,phase:'result'})!==true)return fixed('error','本次明确记忆结果未通过当前核对；未显示其他事实。')}catch{return unknown()}
    if(r.status==='unavailable')return noProfile()
    if(r.status==='busy')return fixed('error','本机正在处理另一条明确记忆命令；未重复送出。')
    if(r.status==='unknown')return unknown()
    if(r.status==='stale')return fixed('error','原记忆已改变；请重新查找核对编号，未更改。')
    if(req.op==='find'||req.op==='show'){
      if(!validRead(r))return fixed('error','无法核对本机记忆。')
      if(r.matches===0)return fixed('success','没有找到匹配的已保存记忆。')
      let fact=null
      if(r.fact!==undefined&&(req.op==='show'||req.reveal===true)){
        fact=boundedFact(r.fact,r.ids)
        if(fact===null)return fixed('error','无法核对这条记忆的内容。')
      }
      views.set(session,{agent,ids:[...r.ids],stamp:[...r.stamp],until:performance.now()+120000})
      if(fact!==null)return fixed('success',fact+'\n'+PRIVATE)
      return fixed('success','匹配 '+r.matches+' 条；编号 '+r.ids.join('、')+(r.matches>r.ids.length?' 等':'')+
        (normal?'。请告诉我要找哪条，避免显示其他内容。':'。如需明确显示一条，用 /memory 显示第N条。')+PRIVATE)
    }
    if(r.status==='saved'&&idOk(r.id)){
      if(req.op==='correct'&&r.id!==req.id)return unknown()
      if(normal&&(req.op==='remember'||req.op==='correct'))views.set(session,{agent,ids:[r.id],savedBody:req.body,until:performance.now()+120000})
      return fixed('success','已在原本机记忆库'+(req.op==='correct'?'更正':'保存')+'，第'+r.id+'条。')
    }
    if(r.status==='unchanged')return fixed('success','原本机记忆已有相同内容，没有改动。')
    if(r.status==='deleted'&&r.id===req.id)return fixed('success','已忘记第'+r.id+'条原记忆。此前官方对话显示的历史不会自动删除。')
    if(r.status==='missing')return fixed('error','没有该编号的记忆；未更改。')
    return fixed('error','记忆命令未通过原本机校验。'+HELP)
  }
}

export function registerMemoryCommand(ctx,access,authorize,review,options){
  return ctx.commands.register({
    definitionId:'@kouwen/dsh-memory-commands',name:'memory',
    description:'叩问：明确记住、查找、查看、更正或忘记本机原记忆',
    input:{hint:'记住：内容 / 查找：关键词 / 忘记第N条'},
    recordInput:false,handler:makeHandler(access,authorize,review,options)
  })
}

// Protected by the official Desktop login-shell merge. File identity was
// selected by the trusted original launcher before starting the same owner
// app; a private path alone is not an owner authorization.
export function selectedMemoryConfig(env=process.env){
  const profile=env.DSH_KOUWEN_MEMORY_PROFILE,repo=env.DSH_KOUWEN_MEMORY_REPO,id=env.DSH_KOUWEN_MEMORY_IDENTITY
  if(typeof id!=='string'||!(/^(?:0|[1-9][0-9]{0,23}):(?:0|[1-9][0-9]{0,23})$/u.test(id)))return null
  const identity=id.split(':')
  try{
    if(!same(proof(profile),identity)||typeof repo!=='string'||!isAbsolute(repo)||realpathSync(repo)!==repo)return null
  }catch{return null}
  return Object.freeze({profile,repo,expectedIdentity:Object.freeze(identity)})
}
export function apply(ctx){
  // No principal in the native slash handler and no default shared/private
  // peer grant. The companion's trusted exact owner connector must supply
  // this local service; absent it, even an existing selected profile is not
  // opened and the command is not registered.
  const owner=ctx.get('kouwenMemoryOwner')
  if(!owner||typeof owner.selectedCurrent!=='function'||typeof owner.authorizeCommand!=='function')return
  const selected=selectedMemoryConfig()
  if(!selected||owner.selectedCurrent(selected)!==true)return
  let access
  try{access=createAccess(selected)}catch{return}
  if(!access)return
  ctx.effect(function*(){
    yield ()=>access.close()
    yield registerMemoryCommand(ctx,access,invocation=>owner.selectedCurrent(selected)===true&&owner.authorizeCommand(invocation)===true)
  },'kouwen explicit owner memory command lifecycle')
}

// The existing official Loader's verified module namespace exposes these
// internal opt-in functions; importing the namespace does not arm a grant,
// register a new Remote or open a socket. The original paired carrier must
// call them with its exact current owner citation and selected archive.
export {createLocalMemoryOwnerConnector,createNormalMemoryOwnerConnector} from './owner-connector.mjs'
export {classifyNormalMemory,attachNaturalMemoryIngress} from './natural-tool.mjs'
export {publishMemoryOwnerReady,runLocalMemorySocket} from './owner-memory-socket.mjs'
