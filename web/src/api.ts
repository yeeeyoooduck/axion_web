const defaultProdBase = 'http://localhost:8000'
const AUTH_TOKEN_KEY = 'axion_auth_token'

export function getApiBase(): string {
  const env = import.meta.env.VITE_API_BASE_URL?.trim()
  if (env) return env.replace(/\/$/, '')
  if (import.meta.env.DEV) return '/api'
  return defaultProdBase
}

function apiUrl(path: string): string {
  const base = getApiBase()
  const p = path.startsWith('/') ? path : `/${path}`
  return base.startsWith('http') ? `${base}${p}` : `${base}${p}`
}

function getAuthToken(): string | null {
  if (typeof window === 'undefined') return null
  return localStorage.getItem(AUTH_TOKEN_KEY)
}

async function authFetch(input: string, init?: RequestInit): Promise<Response> {
  const token = getAuthToken()
  const headers = new Headers(init?.headers ?? {})
  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }
  return fetch(input, { ...init, headers })
}

async function buildApiError(prefix: string, r: Response): Promise<Error> {
  let detail = ''
  try {
    const body = (await r.json()) as { detail?: unknown }
    if (typeof body.detail === 'string') detail = body.detail
  } catch {
  }
  return new Error(`${prefix} ${r.status}${detail ? `: ${detail}` : ''}`)
}

export type AuthUser = {
  id: number
  email: string
}

export type AuthResponse = {
  access_token: string
  token_type: string
  user: AuthUser
}

export type PredictionBlock = {
  id?: number
  side: string
  reason: string
  predicted_close: number | null
  confidence: number | null
  model_name: string
  created_at: string
  horizon_minutes?: number
  evaluates_at?: string
}

export type AiNewsImpact = 'positive' | 'negative' | 'neutral'

export type AiNewsItem = {
  id: string
  time: string
  title: string
  summary: string
  impact: AiNewsImpact
  score: string
  source: string
  tags: string[]
  url?: string | null
  confidence?: number | null
  published_at?: string | null
}

export async function fetchNewsFeed(limit = 30): Promise<AiNewsItem[]> {
  const r = await fetch(apiUrl(`/news/feed?limit=${limit}`))
  if (!r.ok) throw await buildApiError('News feed failed', r)
  const data = (await r.json()) as AiNewsItem[]
  return data.map((item) => ({
    ...item,
    impact: item.impact as AiNewsImpact,
  }))
}

export type SignalResponse = {
  inst_id: string
  bar: string
  ts: string
  close: number
  ema_fast: number | null
  ema_slow: number | null
  rsi: number | null
  prediction: PredictionBlock | null
}

export type CandleRow = {
  inst_id: string
  bar: string
  ts: string
  open: number
  high: number
  low: number
  close: number
  vol: number
  confirm: boolean
}

export type HealthResponse = {
  status: string
  env: string
}

export async function registerUser(email: string, password: string): Promise<AuthResponse> {
  const r = await fetch(apiUrl('/auth/register'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  })
  if (!r.ok) throw new Error(`auth/register ${r.status}`)
  return r.json() as Promise<AuthResponse>
}

export async function loginUser(email: string, password: string): Promise<AuthResponse> {
  const r = await fetch(apiUrl('/auth/login'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password }),
  })
  if (!r.ok) throw new Error(`auth/login ${r.status}`)
  return r.json() as Promise<AuthResponse>
}

export async function fetchCurrentUser(): Promise<AuthUser> {
  const r = await authFetch(apiUrl('/auth/me'))
  if (!r.ok) throw new Error(`auth/me ${r.status}`)
  return r.json() as Promise<AuthUser>
}

export type SignalHistoryRow = {
  id: number
  inst_id: string
  bar: string
  ts: string
  side: string
  reason: string
  predicted_close: number | null
  confidence: number | null
  model_name: string
  created_at: string
  horizon_minutes: number
  evaluates_at: string
  entry_close: number | null
  exit_bar_ts: string | null
  exit_close: number | null
  profit_pct: number | null
  outcome_status: 'pending' | 'settled' | 'no_trade' | 'missing_entry'
  window_len: number | null
  ml_abs_err_pct: number | null
  directional_ok: boolean | null
}

export type PredictionHistoryPage = {
  items: SignalHistoryRow[]
  total: number
}

export type PnlSummaryResponse = {
  warmup_skip: number
  closed_trades: number
  wins: number
  sum_pct: number
  compound_pct: number
  calculator_total_return_pct?: number
  history_months_estimate?: number
}

export type AccountTradeRow = {
  id: number
  symbol: string
  side: 'long' | 'short'
  status: 'open' | 'closed'
  stake_usdt: number
  leverage: number
  entry_price: number
  amount_btc: number
  close_price: number | null
  pnl_usdt: number | null
  pnl_pct: number | null
  opened_at: string
  closed_at: string | null
}

export type AccountSummaryResponse = {
  balance_usdt: number
  auto_trading_enabled: boolean
  auto_trade_stake_usdt: number
  auto_trade_leverage: number
  open_positions: AccountTradeRow[]
}

function urlOnPage(rel: string): URL {
  const s = apiUrl(rel)
  if (s.startsWith('http')) return new URL(s)
  return new URL(s, window.location.origin)
}

export async function fetchHealth(): Promise<HealthResponse> {
  const r = await authFetch(apiUrl('/health'))
  if (!r.ok) throw new Error(`health ${r.status}`)
  return r.json()
}

export async function fetchAccountSummary(): Promise<AccountSummaryResponse> {
  const r = await authFetch(apiUrl('/account/summary'))
  if (!r.ok) throw new Error(`account/summary ${r.status}`)
  return r.json() as Promise<AccountSummaryResponse>
}

export async function setAutoTradingConfig(payload: {
  enabled: boolean
  stake_usdt?: number
  leverage?: number
}): Promise<AccountSummaryResponse> {
  const r = await authFetch(apiUrl('/account/auto-trading'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!r.ok) throw new Error(`account/auto-trading ${r.status}`)
  return r.json() as Promise<AccountSummaryResponse>
}

export async function fetchAccountTradesHistory(
  status: 'all' | 'open' | 'closed' = 'all',
  limit = 500,
): Promise<AccountTradeRow[]> {
  const u = urlOnPage('/account/trades/history')
  u.searchParams.set('status', status)
  u.searchParams.set('limit', String(limit))
  const r = await authFetch(u.toString())
  if (!r.ok) throw new Error(`account/trades/history ${r.status}`)
  return r.json() as Promise<AccountTradeRow[]>
}

export async function openAccountTrade(payload: {
  symbol: string
  side: 'long' | 'short'
  stake_usdt: number
  leverage: number
  entry_price: number
}): Promise<AccountSummaryResponse> {
  const r = await authFetch(apiUrl('/account/trades/open'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!r.ok) throw await buildApiError('account/trades/open', r)
  return r.json() as Promise<AccountSummaryResponse>
}

export async function closeAccountTrade(
  tradeId: number,
  closePrice: number,
): Promise<AccountSummaryResponse> {
  const r = await authFetch(apiUrl(`/account/trades/${tradeId}/close`), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ close_price: closePrice }),
  })
  if (!r.ok) throw new Error(`account/trades/${tradeId}/close ${r.status}`)
  return r.json() as Promise<AccountSummaryResponse>
}

export async function fetchSignal(
  instId: string,
  bar: string,
): Promise<SignalResponse | null> {
  const u = urlOnPage('/signals/latest')
  u.searchParams.set('inst_id', instId)
  u.searchParams.set('bar', bar)
  const r = await authFetch(u.toString())
  if (!r.ok) throw new Error(`signals/latest ${r.status}`)
  return r.json()
}

export async function fetchCandlesRecent(
  instId: string,
  bar: string,
  limit = 300,
  live = true,
): Promise<CandleRow[]> {
  const u = urlOnPage('/candles/recent')
  u.searchParams.set('inst_id', instId)
  u.searchParams.set('bar', bar)
  u.searchParams.set('limit', String(limit))
  u.searchParams.set('live', live ? 'true' : 'false')
  const r = await authFetch(u.toString())
  if (!r.ok) throw new Error(`candles/recent ${r.status}`)
  return r.json()
}

export async function fetchPredictionsHistory(
  instId: string,
  bar: string,
  limit?: number,
  offset?: number,
): Promise<PredictionHistoryPage> {
  const u = urlOnPage('/predictions/history')
  u.searchParams.set('inst_id', instId)
  u.searchParams.set('bar', bar)
  if (limit != null) u.searchParams.set('limit', String(limit))
  if (offset != null) u.searchParams.set('offset', String(offset))
  const r = await authFetch(u.toString())
  if (!r.ok) throw new Error(`predictions/history ${r.status}`)
  return r.json() as Promise<PredictionHistoryPage>
}

export async function fetchPublicSignalStats(
  instId = 'BTC-USDT',
  bar = '1H',
  warmupSkip?: number,
): Promise<PnlSummaryResponse> {
  const u = urlOnPage('/public/signal-stats')
  u.searchParams.set('inst_id', instId)
  u.searchParams.set('bar', bar)
  if (warmupSkip != null) u.searchParams.set('warmup_skip', String(warmupSkip))
  const r = await fetch(u.toString())
  if (!r.ok) throw new Error(`public/signal-stats ${r.status}`)
  return r.json() as Promise<PnlSummaryResponse>
}

export async function fetchPredictionsPnlSummary(
  instId: string,
  bar: string,
  warmupSkip?: number,
): Promise<PnlSummaryResponse> {
  const u = urlOnPage('/predictions/pnl-summary')
  u.searchParams.set('inst_id', instId)
  u.searchParams.set('bar', bar)
  if (warmupSkip != null) u.searchParams.set('warmup_skip', String(warmupSkip))
  const r = await authFetch(u.toString())
  if (!r.ok) throw new Error(`predictions/pnl-summary ${r.status}`)
  return r.json() as Promise<PnlSummaryResponse>
}

export async function fetchPredictionsPrevious(
  instId: string,
  bar: string,
  limit = 3,
): Promise<{ rows: SignalHistoryRow[]; apiEndpointMissing: boolean }> {
  const u = urlOnPage('/predictions/previous')
  u.searchParams.set('inst_id', instId)
  u.searchParams.set('bar', bar)
  u.searchParams.set('limit', String(limit))
  const r = await authFetch(u.toString())
  if (r.status === 404) {
    return { rows: [], apiEndpointMissing: true }
  }
  if (!r.ok) throw new Error(`predictions/previous ${r.status}`)
  const rows: SignalHistoryRow[] = await r.json()
  return { rows, apiEndpointMissing: false }
}

export async function triggerCollect(): Promise<{ task_id: string }> {
  const r = await authFetch(apiUrl('/tasks/collect'), { method: 'POST' })
  if (!r.ok) throw new Error(`tasks/collect ${r.status}`)
  return r.json()
}
