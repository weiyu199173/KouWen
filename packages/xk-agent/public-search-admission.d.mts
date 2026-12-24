/** Type declaration for the existing runtime-validated local relay config. */
export interface PublicSearchConfig {
  searchPort: number
  token: string
  searchAllowed: boolean
}
export function validPublicSearch(value: unknown): value is PublicSearchConfig
export const name: 'kouwen-public-search-admission'
export const inject: readonly ['llm', 'tools']
export function apply(ctx: unknown, config: unknown): void
