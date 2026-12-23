// Local evidence admission ONLY. Not consent, a transport, a frame store, or an input plan.
// The host must construct the expected evidence from separately witnessed, already approved
// previews of the same live utterance; NEVER from the candidate buffers or an SDK receipt.
import {createHash} from 'node:crypto'

export const referenceLegend = '第一张是讲话时的历史画面，仅用于理解指代；第二张是当前画面。两图都不是授权或执行结果。'
export type Role = 'speaking' | 'current'
type Expected = {origin: object; ordinal: number; role: Role; pngSha256: string}
type Sample = {origin: object; ordinal: number; role: Role; png: Buffer}
export type PairEvidence = {origin: object; expected: readonly Expected[]; stillCurrent: () => boolean}
const roles = ['speaking', 'current'] as const
const pngHeader = Buffer.from('89504e470d0a1a0a','hex')

// Return only a local reference receipt. Deliberately return no buffers/capability to upload.
// origin is private object identity for ONE task/revision/surface/runner; not a wire id.
// Lifetime, exact utterance and source-clock checks belong to the issuer's stillCurrent().
export function matchReferenceRoles(ctx: PairEvidence, samples: readonly Sample[]) {
  try {
    if (!ctx.origin || typeof ctx.origin !== 'object' || ctx.stillCurrent() !== true ||
        !Array.isArray(ctx.expected) || !Array.isArray(samples) ||
        ctx.expected.length !== 2 || samples.length !== 2) return null
    const [older, newer] = ctx.expected
    if (!(older.ordinal < newer.ordinal)) return null
    for (const [i, role] of roles.entries()) {
      const e = ctx.expected[i], s = samples[i]
      if (e.role !== role || s.role !== role || e.origin !== ctx.origin || s.origin !== ctx.origin ||
          !Number.isSafeInteger(e.ordinal) || e.ordinal < 1 || s.ordinal !== e.ordinal ||
          !Buffer.isBuffer(s.png) || s.png.length < 8 || s.png.length > 2 * 1024 * 1024 ||
          !s.png.subarray(0,8).equals(pngHeader) || !/^[a-f0-9]{64}$/.test(e.pngSha256) ||
          createHash('sha256').update(s.png).digest('hex') !== e.pngSha256) return null
    }
    if (ctx.stillCurrent() !== true) return null
    return Object.freeze({speaking: older.ordinal, current: newer.ordinal})
  } catch { return null }
}
