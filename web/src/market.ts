export const FIXED_INST_ID = 'BTC-USDT'
export const FIXED_BAR = '1H'
export const CHART_CANDLE_LIMIT = 5000
export const CHART_VISIBLE_BARS = 96
export const PNL_SKIP_FIRST_SIGNALS = 500

export function formatDisplayDateTime(iso: string | null | undefined): string {
  if (iso == null || iso === '') return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return String(iso)
  return d.toLocaleString()
}
