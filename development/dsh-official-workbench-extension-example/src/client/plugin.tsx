/** Official browser half. One transient input dialog; no task store. */
import type { Context } from '@deepseek-ai/cordis'
import type {} from '@deepseek-ai/dsh-client-ui-layout/client'
import type {} from '@deepseek-ai/dsh-client-ui-renderer/client'
import { createSnapshotStore } from '@deepseek-ai/dsh-client-store'
import { Button, Modal } from '@deepseek-ai/dsh-client-ui-primitives/client'
import type { HostObservable, PropsHooks, PropsLocale, PropsRuntime } from '@deepseek-ai/dsh-client-ui-slots/client'
import { useRef, useState } from 'react'
import { dictionaries, NS, registerWorkbenchActions, sendInstruction, type InstructionRequest } from './workbench-actions.ts'

type DialogRequest=InstructionRequest & {readonly serial:number}
interface Injected {
  hooks: { instructionRequest: HostObservable<DialogRequest|null> }
  dismiss: (request: DialogRequest)=>void
  submit: (request: DialogRequest,text:string)=>void
}
type DialogProps=PropsRuntime<'shell.overlay'> & PropsLocale<typeof NS> & Omit<Injected,'hooks'> & PropsHooks<Injected['hooks']>
function InstructionDialog({useInstructionRequest,dismiss,submit,t}:DialogProps){
  const request=useInstructionRequest(value=>value)
  return request===null?null:<InstructionForm key={request.serial} request={request} dismiss={dismiss} submit={submit} t={t}/>
}
function InstructionForm({request,dismiss,submit,t}:{request:DialogRequest;dismiss:Injected['dismiss'];submit:Injected['submit'];t:DialogProps['t']}){
  const [text,setText]=useState('');const sent=useRef(false)
  const close=()=>{if(!sent.current)dismiss(request)}
  const send=()=>{if(sent.current||!text.trim())return;sent.current=true;submit(request,text)}
  return <Modal open onClose={close} closeLabel={t('close')} title={t(request.mode==='queue'?'queue.title':'steer.title')} description={request.displayTitle}
    footer={<><Button variant="outline" onClick={close}>{t('cancel')}</Button><Button variant="primary" disabled={!text.trim()} onClick={send}>{t('send')}</Button></>}>
    <textarea aria-label={t('instruction')} data-modal-autofocus rows={4} value={text} onChange={event=>setText(event.target.value)}/>
  </Modal>
}
export const inject=['contextMenus','locale','remoteAccess','sessions','uiWorkspace','slots']
export function apply(ctx:Context):void{
  const lifetime=new AbortController();const pending=createSnapshotStore<DialogRequest|null>(null);let serial=0
  ctx.effect(()=>()=>{lifetime.abort();pending.set(null)},'KouWen example: transient dialog lifetime')
  ctx.effect(()=>ctx.locale.register(NS,dictionaries),'KouWen example: dictionaries')
  registerWorkbenchActions(ctx,request=>{if(!lifetime.signal.aborted)pending.set({...request,serial:++serial})},lifetime.signal)
  const current=(request:DialogRequest)=>pending.getSnapshot()?.serial===request.serial&&!lifetime.signal.aborted
  const injected=():Injected=>({hooks:{instructionRequest:pending},dismiss:request=>{if(current(request))pending.set(null)},submit:(request,text)=>{
    if(!current(request))return;pending.set(null);void sendInstruction(ctx,request,text,lifetime.signal)
  }})
  ctx.slots.inject('shell.overlay',()=>ctx.slots.register({name:'shell.overlay',id:'kouwen.example.instruction-dialog',locale:NS,inject:injected},InstructionDialog))
}
