/**
 * Independent official DSH client-interface example (not a desktop bridge).
 * Call only from an explicit user action inside the already authenticated
 * official workbench, passing its selected Session identity. No credential
 * processing, external requests, history inspection, automatic selection,
 * session creation, task storage, retry loop or alternative transport.
 * DSH owns authorization, queued work, receipts, and Agent lifecycle.
 */
import type { ISession, ISessions } from '@deepseek-ai/dsh-api-session-controller/client'
import type { UiWorkspace } from '@deepseek-ai/dsh-client-ui-workspace/client'

declare module '@deepseek-ai/dsh-api-session-controller/client' {
  interface SessionReferenceSourceMap {
    kouwenExplicitDelegationExample: unknown
  }
}

type SelectedSession = ISession['sessionId']
type Delivery = 'queue' | 'steer'
type SessionOperations = Pick<ISessions, 'using'>
type SelectedWorkspace = Pick<UiWorkspace, 'openSession'>
const source = 'kouwenExplicitDelegationExample' as const

function checkSelection(selected: SelectedSession): void {
  if (typeof selected !== 'string' || !selected.trim()) throw new TypeError('Select an existing official Session first')
}

function checkExactSession(selected: SelectedSession, reference: {
  readonly sessionId: SelectedSession
  readonly binding: { readonly session: ISession }
}): ISession {
  const session = reference.binding.session
  if (reference.sessionId !== selected || session.sessionId !== selected) throw new Error('Selected official Session changed')
  return session
}

/**
 * Submit one explicit instruction into the already selected Session. Queue
 * and Steer preserve the original official semantics. The result is official
 * admission/transport outcome, not proof the task finished. An uncertain
 * outcome stays uncertain; there is no automatic resend.
 */
export async function submitSelectedSession(
  sessions: SessionOperations, selected: SelectedSession,
  text: string, mode: Delivery, signal?: AbortSignal,
): ReturnType<ISession['prompt']> {
  checkSelection(selected)
  if (typeof text !== 'string' || !text.trim()) throw new TypeError('An explicit nonempty instruction is required')
  if (mode !== 'queue' && mode !== 'steer') throw new TypeError('Choose the official queue or steer mode')
  signal?.throwIfAborted()
  return sessions.using(selected, { source, connection: false, ...(signal ? { signal } : {}) }, async reference => {
    const session = checkExactSession(selected, reference)
    signal?.throwIfAborted()
    const content = [{ type: 'text' as const, text }]
    const submission = session.beginSubmission({ mode, text, attachments: [] })
    try {
      signal?.throwIfAborted()
    } catch (error) {
      // Only before prompt() was reached. After the call begins, the official
      // Session owns admission/retirement; never fabricate failure or resend.
      submission.abandon()
      throw error
    }
    return session.prompt(content, mode, signal, submission.requestId)
  })
}

/**
 * Stop the explicitly selected live turn through DSH. Do not send Stop text
 * or create a new Session. Pending FIFO work is preserved as documented by
 * DSH. The prior prompt's AbortSignal is not reused for this stop action.
 */
export async function stopSelectedSession(
  sessions: SessionOperations, selected: SelectedSession,
): ReturnType<ISession['cancel']> {
  checkSelection(selected)
  return sessions.using(selected, { source, connection: false }, reference =>
    checkExactSession(selected, reference).cancel())
}

/** An explicit official navigation request, not a claim of visible success. */
export function openSelectedSession(workspace: SelectedWorkspace, selected: SelectedSession): void {
  checkSelection(selected)
  workspace.openSession(selected)
}
