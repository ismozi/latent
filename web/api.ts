export type Task = {
  title: string
  question: string
  kind: string
  labels: string[]
  description: string
  tags: string
}
export type Method = { signal: string; model: string; score: number }
export type Run = {
  id: number
  code: string
  level: string
  n: number
  created: number
  finished?: number
  origin: string
  status: 'Queued' | 'Running' | 'Complete' | 'Cancelled' | 'Failed'
  phase: string
  done: number
  task: Task
  error?: string
  seed: number
  accuracy: number
  lower: number
  upper: number
  correct: number
  baseline: number
  qualified: boolean
  practice: number
  methods: Method[]
  columns?: string[]
  guesses: number[]
  answers: number[]
  majority: number
}
export type Market = {
  id: string
  title: string
  buyer: string
  price: number
  keywords: string
  use: string
  validate: string
  saved?: boolean
  source?: string
  run?: number
  terms?: string[]
  score?: number
}
export type Lab = {
  runs: Run[]
  problems: Record<string, Task>
  matches: Market[]
  markets: Market[]
  now: number
  settings: { minutes: number; enabled: number; next: number }
}
export type Panel =
  | { type: 'settings' | 'guide' | 'activity' }
  | { type: 'create'; code?: string; run?: Run }
  | { type: 'experiment'; id: number }
  | { type: 'market'; id: string }
  | { type: 'editMarket'; market?: Market }
  | { type: 'template'; code: string }

export async function request<T = unknown>(route: string, body?: unknown, method = 'POST'): Promise<T> {
  const res = await fetch(
    '/api/' + route,
    body !== undefined
      ? {
          method,
          headers: { 'Content-Type': 'application/json', 'X-Latent': '1' },
          body: JSON.stringify(body),
        }
      : {},
  )
  if (!res.ok) {
    const err = await res.json().catch(() => ({})),
      msg = err.detail
    throw Error(typeof msg === 'string' ? msg : (msg?.[0]?.msg ?? 'The request failed. Please try again.'))
  }
  return res.json()
}
export function pct(p: number) {
  return (p * 100).toFixed(1).replace(/\.0$/, '') + '%'
}
export function gain(r: Run) {
  const diff = (r.accuracy - r.baseline) * 100
  return (diff > 0 ? '+' : '') + diff.toFixed(1).replace(/\.0$/, '') + ' pp'
}
export function date(t: number) {
  return new Date(t * 1000).toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}
export const dollars = (n: number) => '$' + n.toLocaleString('en-US')
export const pending = (r: Run) => r.status === 'Running' || r.status === 'Queued'
export const idText = (id: number) => '#' + String(id).padStart(3, '0')
export function marketsFor(l: Lab) {
  return l.markets.map((m) => l.matches.find((v) => v.id === m.id) || m)
}
