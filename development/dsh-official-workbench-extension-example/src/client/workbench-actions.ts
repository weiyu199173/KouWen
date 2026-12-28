/** Official DSH workbench context menu registration. No Host or external bridge. */
import type { Context } from '@deepseek-ai/cordis'
import type {} from '@deepseek-ai/dsh-api-remote-access/client'
import type { ISession, ISessions } from '@deepseek-ai/dsh-api-session-controller/client'
import type { WorkspaceId } from '@deepseek-ai/dsh-api-workspace-controller/client'
import type {} from '@deepseek-ai/dsh-client-locale/client'
import type {} from '@deepseek-ai/dsh-client-ui-context-menu/client'
import type {} from '@deepseek-ai/dsh-client-ui-workspace/client'
import { openSelectedSession, stopSelectedSession, submitSelectedSession } from './selected-session-example.ts'

export type SessionId = ISession['sessionId']
export type Delivery = 'queue' | 'steer'
export interface InstructionRequest {
  readonly sessionId: SessionId
  readonly displayTitle: string
  readonly mode: Delivery
}
export const NS = 'kouwen.explicitDelegation' as const
const en = {
  create: 'Create conversation (KouWen example)',
  queue: 'Queue instruction (KouWen example)…',
  steer: 'Steer Session (KouWen example)…',
  stop: 'Stop running turn (KouWen example)',
  open: 'Open conversation',
  created: 'DSH created a conversation. Open it when ready.',
  accepted: 'DSH accepted this instruction; it has not necessarily completed.',
  stopped: 'DSH accepted the stop request; queued work remains with DSH.',
  uncertain: 'DSH did not confirm this action. Check its official conversation; no automatic retry.',
  refused: 'This action is not permitted for the selected target.',
  'queue.title': 'Queue an instruction', 'steer.title': 'Steer this Session',
  instruction: 'Instruction', cancel: 'Cancel', send: 'Send', close: 'Close',
} as const
const zh: Record<keyof typeof en,string> = {
  create: '创建会话（叩问示例）', queue: '排队指令（叩问示例）…', steer: '调整当前执行（叩问示例）…',
  stop: '停止当前执行（叩问示例）', open: '打开会话', created: 'DSH 已创建会话，可选择打开。',
  accepted: 'DSH 已接收指令，尚不代表任务完成。', stopped: 'DSH 已接收停止请求，排队工作仍由 DSH 处理。',
  uncertain: 'DSH 未确认此次操作。请核对官会话，不会自动重试。', refused: '所选对象不允许此操作。',
  'queue.title': '排队指令', 'steer.title': '调整此会话当前执行', instruction: '指令', cancel: '取消', send: '发送', close: '关闭',
}
export const dictionaries = { en, zh }
declare module '@deepseek-ai/dsh-client-ui-slots/client' {
  interface LocaleNamespaceMap {
    [NS]: keyof typeof en
  }
}
export async function createSelectedWorkspace(sessions: Pick<ISessions,'create'>, workspaceId: WorkspaceId): Promise<SessionId> {
  if (typeof workspaceId !== 'string' || !workspaceId.trim()) throw new TypeError('Choose an existing Workspace explicitly')
  return sessions.create({ workspaceId })
}
/** Register contributions only. The official menu dispatches run() for a user's selected action. */
export function registerWorkbenchActions(ctx: Context, openInstruction: (request: InstructionRequest) => void, signal: AbortSignal): void {
  const t = ctx.locale.bind(NS)
  const canCreate = (id: WorkspaceId) => !signal.aborted && ctx.remoteAccess.source('workspace', id, 'session/create').getSnapshot()
  const canPrompt = (id: SessionId) => !signal.aborted && ctx.remoteAccess.source('session', id, 'session/prompt').getSnapshot()
  const canStop = (id: SessionId) => !signal.aborted && ctx.remoteAccess.source('session', id, 'session/cancel').getSnapshot()
  const notice = (key: 'uncertain'|'refused'|'accepted'|'stopped', ok = false) => { if (!signal.aborted) ctx.contextMenus.notify(t(key),ok) }
  ctx.effect(() => ctx.contextMenus.register({
    id: 'kouwen.example.create', target: 'workspace', order: 200,
    observe: ({workspaceId}) => [ctx.locale,ctx.remoteAccess.source('workspace',workspaceId,'session/create')],
    resolve: ({workspaceId}) => !canCreate(workspaceId) ? [] : [{
      id:'create',label:t('create'),run:async()=>{
        if (!canCreate(workspaceId)) { notice('refused');return }
        try {
          const id=await createSelectedWorkspace(ctx.sessions,workspaceId)
          if (!signal.aborted) ctx.contextMenus.notify(t('created'),true,{
            label:t('open'),failureLabel:t('uncertain'),run:()=>{if(!signal.aborted)openSelectedSession(ctx.uiWorkspace,id)},
          })
        } catch { notice('uncertain') }
      },
    }],
  }), 'KouWen explicit example: workspace menu')
  ctx.effect(() => ctx.contextMenus.register({
    id:'kouwen.example.session',target:'session',order:475,
    observe:({sessionId})=>[ctx.locale,ctx.remoteAccess.source('session',sessionId,'session/prompt'),ctx.remoteAccess.source('session',sessionId,'session/cancel')],
    resolve:({sessionId,displayTitle})=>[
      ...(canPrompt(sessionId)?(['queue','steer'] as const).map(mode=>({
        id:mode,label:t(mode),run:()=>{
          if(!canPrompt(sessionId)){notice('refused');return}
          openInstruction({sessionId,displayTitle,mode})
        },
      })):[]),
      ...(canStop(sessionId)?[{id:'stop',label:t('stop'),run:async()=>{
        if(!canStop(sessionId)){notice('refused');return}
        try {const result=await stopSelectedSession(ctx.sessions,sessionId);notice(result.ok?'stopped':'uncertain',result.ok)}
        catch {notice('uncertain')}
      }}]:[]),
    ],
  }), 'KouWen explicit example: session menu')
}
/** Only the explicit dialog's Send action calls this; recheck the official permission at admission. */
export async function sendInstruction(ctx: Context, target: InstructionRequest, text:string, signal:AbortSignal):Promise<void>{
  const t=ctx.locale.bind(NS)
  if(signal.aborted)return
  if(!ctx.remoteAccess.source('session',target.sessionId,'session/prompt').getSnapshot()){
    ctx.contextMenus.notify(t('refused'),false);return
  }
  try{
    const result=await submitSelectedSession(ctx.sessions,target.sessionId,text,target.mode,signal)
    if(!signal.aborted)ctx.contextMenus.notify(t(result.ok?'accepted':'uncertain'),result.ok)
  }catch{if(!signal.aborted)ctx.contextMenus.notify(t('uncertain'),false)}
}
