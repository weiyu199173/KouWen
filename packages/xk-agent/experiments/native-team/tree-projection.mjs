/** QA-only projection of *real* official DSH events. A task's board status
 * is agent-reported progress, not proof of a system operation. Never forwards
 * raw session ids, prompts, arguments/results, text, error messages or CoT.
 * This simple one-root fixture deliberately does not support child resumption. */
const str=v=>typeof v==='string'&&v.length>0&&v.length<=256
const n=v=>Number.isSafeInteger(v)&&v>=0
const statuses=new Set(['pending','in_progress','completed','deleted'])
export function createTreeProjection(root){
  if(!str(root))throw Error('root required')
  const nodes=new Map([[root,{ordinal:0,state:'root',last:-1}]])
  const tasks=new Map()
  let live=true,overall='observing'
  function accept(msg){
    if(!live||!msg||typeof msg!=='object')return false
    const p=msg.params
    if(!p||typeof p!=='object')return false
    if(msg.method==='subagent.started'){
      // Direct children only in this bounded experiment.
      if(p.parentSessionId!==root||!str(p.childSessionId)||nodes.has(p.childSessionId)||nodes.size>=3)return false
      nodes.set(p.childSessionId,{ordinal:nodes.size,state:'created',last:-1});return true
    }
    if(msg.method==='subagent.finished'){
      const row=nodes.get(p.childSessionId)
      if(p.parentSessionId!==root||p.agentId!==p.childSessionId||p.provider!=='spawn'||
         !row||row.ordinal===0||['settled','failed'].includes(row.state)||!['ok','error'].includes(p.status))return false
      row.state=p.status==='ok'?'settled':'failed';return true
    }
    if(msg.method!=='session.event')return false
    const row=nodes.get(p.sessionId),e=p.event
    if(!row||!e||!n(e.seq)||e.seq<=row.last||!str(e.type))return false
    row.last=e.seq
    if(row.ordinal!==0&&e.type==='step/start'&&row.state==='created'){
      row.state='working';return true
    }
    if(p.sessionId!==root||e.type!=='team/task')return false // all task rows belong to Lead
    const d=e.data,t=d?.task
    if(d?.version!==2||d.teamId!==root||!t||!/^task-[1-9][0-9]{0,5}$/.test(t.id)||
       !n(t.revision)||t.revision===0||!statuses.has(t.status)||!Array.isArray(t.blockedBy)||
       t.blockedBy.length>2||t.blockedBy.some(x=>!tasks.has(x)||x===t.id)||
       (t.status==='in_progress'||t.status==='completed')&&!nodes.has(t.ownerId))return false
    const old=tasks.get(t.id)
    if(old?t.revision!==old.revision+1:t.revision!==1||tasks.size>=2||t.status!=='pending')return false
    tasks.set(t.id,{task:t.id,revision:t.revision,status:t.status,
      owner:nodes.get(t.ownerId)?.ordinal??null})
    return true
  }
  function snapshot(){return {overall,children:[...nodes.values()].filter(r=>r.ordinal)
    .map(r=>({ordinal:r.ordinal,state:r.state})),
    tasks:[...tasks.values()].map(t=>({...t}))}}
  // Only invoked after original official session/wait actually fulfilled and
  // the parent produced the independently expected fixture summary.
  function finish({treeWait,rootReply}){
    if(!live||treeWait!==true||rootReply!==true||nodes.size!==3||tasks.size!==2||
       [...nodes.values()].some(r=>r.ordinal&&r.state!=='settled')||
       [...tasks.values()].some(t=>t.status!=='completed'))return false
    live=false;overall='fixture-complete';return true
  }
  function withdraw(){live=false;overall='withdrawn-locally'}
  return {accept,snapshot,finish,withdraw}
}
