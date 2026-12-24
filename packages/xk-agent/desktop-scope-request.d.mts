/** Types for the runtime-validated local-only proposal metadata. */
import type { RunResult } from '@deepseek-ai/dsh-sdk-client'
export type DesktopScopeNeed = 'observe' | 'operate'
export type DesktopRequestEvidence = Readonly<{
  schema: 1
  streams: number
  toolAttempts: number
  executed: boolean
  settled: boolean
  denied: number
  need: DesktopScopeNeed | null
}>
export const name: 'kouwen-desktop-scope-request'
export const inject: readonly ['llm', 'tools']
export const REQUEST_TOOL: 'request_desktop_scope'
export const REQUEST_ACK: string
export function validNeed(value: unknown): value is DesktopScopeNeed
export interface DesktopRequestGate {
  snapshot(): DesktopRequestEvidence
  admitStream(request: unknown): boolean
  admitTool(execution: unknown): boolean
  execute(args: unknown, execution: unknown): string
  settle(execution: unknown, result: unknown): boolean
}
export function createDesktopRequestGate(rootSessionId: string, definition: unknown,
  options?: { publish?: (evidence: DesktopRequestEvidence) => void }): Readonly<DesktopRequestGate>
export function confirmedScopeRequest(result: RunResult, root: string, evidence: unknown): Readonly<{need: DesktopScopeNeed | null}> | null
export function apply(ctx: unknown, config: unknown): void
