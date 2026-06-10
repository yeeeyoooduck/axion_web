import { useEffect, useMemo, useState } from 'react'
import { ChevronDown, Clock } from 'lucide-react'
import type { SignalResponse } from '../api'
import { formatDisplayDateTime } from '../market'
import {
  fmtPrice,
  indicatorsFromSignal,
  mlDirectionMeta,
  modelLabel,
  logicBulletsForDisplay,
  parseSignalDetails,
  signalSideMeta,
  type IndicatorRow,
} from '../utils/signalReason'

type Props = {
  signal: SignalResponse | null
  loading?: boolean
}

const toneStyles = {
  long: 'bg-green-50 text-[var(--color-brand-green)] border-green-200',
  short: 'bg-red-50 text-red-600 border-red-200',
  flat: 'bg-[#F0F4F8] text-[var(--color-text-muted)] border-[var(--color-border)]',
} as const

function MetricCard({
  label,
  value,
  sub,
  accent = 'blue',
}: {
  label: string
  value: string
  sub?: string
  accent?: 'blue' | 'green'
}) {
  const styles =
    accent === 'green'
      ? 'bg-green-50/60 border-green-100'
      : 'bg-[#EEF2FF]/80 border-blue-100'
  const labelColor =
    accent === 'green' ? 'text-[var(--color-brand-green)]' : 'text-[var(--color-brand-blue)]'

  return (
    <div className={`rounded-xl border px-3 py-2.5 ${styles}`}>
      <div
        className={`text-[10px] font-semibold uppercase tracking-wide mb-0.5 ${labelColor}`}
      >
        {label}
      </div>
      <div className="text-sm font-bold text-[var(--color-text-dark)] tabular-nums leading-tight">
        {value}
      </div>
      {sub && (
        <div className="text-[10px] text-[var(--color-text-muted)] mt-0.5">{sub}</div>
      )}
    </div>
  )
}

function IndicatorGrid({ rows }: { rows: IndicatorRow[] }) {
  if (!rows.length) return null
  const accents = [
    'border-t-[var(--color-brand-blue)]',
    'border-t-[#4285F4]',
    'border-t-[var(--color-brand-green)]',
  ]
  return (
    <div>
      <div className="text-[10px] font-semibold uppercase tracking-wide text-[var(--color-brand-blue)] mb-2">
        Индикаторы
      </div>
      <div className="grid grid-cols-3 gap-2">
        {rows.map((row, i) => (
          <div
            key={row.name}
            className={`rounded-lg border border-[var(--color-border)] bg-white px-2 py-2 text-center border-t-2 ${accents[i % accents.length]}`}
          >
            <div className="text-[10px] text-[var(--color-text-muted)]">{row.name}</div>
            <div className="text-xs font-bold tabular-nums text-[var(--color-text-dark)] mt-0.5">
              {row.value}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

function SignalDetails({
  signal,
  predictedClose,
  confidence,
  reason,
}: {
  signal: SignalResponse
  predictedClose: number | null | undefined
  confidence: number | null | undefined
  reason: string
}) {
  const parsed = useMemo(() => parseSignalDetails(reason), [reason])
  const displayLogic = useMemo(() => logicBulletsForDisplay(reason), [reason])
  const indicators = useMemo(() => {
    const fromApi = indicatorsFromSignal(signal)
    return fromApi.length ? fromApi : parsed.indicators
  }, [signal, parsed.indicators])

  const mlDir = parsed.ml?.direction
  const mlDirMeta = mlDir ? mlDirectionMeta(mlDir) : null

  const confPct =
    confidence != null ? Math.round(Math.min(100, confidence * 100)) : null

  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-2">
        {predictedClose != null && (
          <MetricCard
            label="Цель LSTM"
            value={`$${fmtPrice(predictedClose)}`}
            sub={
              mlDirMeta
                ? `направление: ${mlDirMeta.label}`
                : 'прогноз на следующий бар'
            }
            accent="blue"
          />
        )}
        {confPct != null && (
          <div className="rounded-xl border border-blue-100 bg-[#EEF2FF]/80 px-3 py-2.5">
            <div className="text-[10px] font-semibold uppercase tracking-wide text-[var(--color-brand-blue)] mb-1">
              Уверенность
            </div>
            <div className="text-sm font-bold text-[var(--color-text-dark)] tabular-nums">
              {confPct}%
            </div>
            <div className="mt-1.5 h-1.5 rounded-full bg-blue-100 overflow-hidden">
              <div
                className="h-full rounded-full bg-[var(--color-brand-blue)] transition-all"
                style={{ width: `${confPct}%` }}
              />
            </div>
          </div>
        )}
      </div>

      <div className="flex items-center gap-2 text-[10px] text-[var(--color-text-muted)] px-2.5 py-2 rounded-xl bg-[#F0F4F8] border border-[var(--color-border)]">
        <Clock size={12} className="shrink-0 text-[var(--color-brand-blue)]" />
        <span>
          Свеча{' '}
          <strong className="font-medium text-[var(--color-text-dark)]">
            {formatDisplayDateTime(signal.ts)}
          </strong>
          {signal.close != null && (
            <span className="ml-2">
              Close{' '}
              <strong className="tabular-nums text-[var(--color-brand-green)]">
                ${fmtPrice(signal.close)}
              </strong>
            </span>
          )}
        </span>
      </div>

      {displayLogic.length > 0 && (
        <div className="rounded-xl border border-blue-100 bg-[#EEF2FF]/50 px-3 py-2.5">
          <div className="text-[10px] font-semibold uppercase tracking-wide text-[var(--color-brand-blue)] mb-1.5">
            Почему так
          </div>
          <ul className="space-y-1.5">
            {displayLogic.map((line, i) => (
              <li
                key={i}
                className="text-xs leading-relaxed text-[var(--color-text-dark)] pl-3 relative before:content-[''] before:absolute before:left-0 before:top-[0.55em] before:w-1.5 before:h-1.5 before:rounded-full before:bg-[var(--color-brand-blue)]"
              >
                {line}
              </li>
            ))}
          </ul>
        </div>
      )}

      <IndicatorGrid rows={indicators} />

      {signal?.prediction?.reason?.includes('Новости:') ||
      signal?.prediction?.reason?.includes('новост') ||
      signal?.prediction?.reason?.includes('сентимент') ? (
        <p className="text-[10px] text-center text-[var(--color-text-muted)] pt-0.5">
          В расчёте учтена лента новостей ИИ
        </p>
      ) : null}
    </div>
  )
}

export function SignalPanel({ signal, loading }: Props) {
  const [expanded, setExpanded] = useState(false)
  const pred = signal?.prediction
  const meta = signalSideMeta(pred?.side)
  const mlChip = modelLabel(pred?.model_name)

  useEffect(() => {
    setExpanded(false)
  }, [pred?.id, pred?.created_at, pred?.side])

  return (
    <div className="bg-white p-4 rounded-2xl border border-[var(--color-border)] shadow-sm">
      <div className="flex items-center justify-between gap-2 mb-3">
        <h3 className="font-bold text-sm">Сигнал</h3>
        <span className="text-[10px] font-semibold uppercase tracking-wide px-2 py-0.5 rounded-md bg-[#EEF2FF] text-[var(--color-brand-blue)]">
          {mlChip}
        </span>
      </div>

      {loading && !pred ? (
        <p className="text-xs text-[var(--color-text-muted)]">Загрузка сигнала…</p>
      ) : !pred ? (
        <p className="text-xs text-[var(--color-text-muted)]">
          Нет предсказания — дождитесь worker или нажмите «Обновить».
        </p>
      ) : (
        <>
          <div
            className={`w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl border text-sm font-black text-center ${toneStyles[meta.tone]}`}
          >
            {meta.action}
            <span className="font-semibold opacity-70 text-xs">{meta.label}</span>
          </div>

          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="mt-3 w-full flex items-center justify-center gap-1.5 py-1.5 rounded-lg text-xs font-medium text-white bg-[var(--color-brand-blue)] hover:opacity-90 transition-opacity shadow-sm shadow-blue-500/20"
            aria-expanded={expanded}
          >
            {expanded ? 'Свернуть' : 'Подробнее'}
            <ChevronDown
              size={14}
              className={`transition-transform duration-200 ${expanded ? 'rotate-180' : ''}`}
            />
          </button>

          {expanded && signal && (
            <div className="mt-3 pt-3 border-t border-[var(--color-border)]">
              <SignalDetails
                signal={signal}
                predictedClose={pred.predicted_close}
                confidence={pred.confidence}
                reason={pred.reason}
              />
            </div>
          )}
        </>
      )}
    </div>
  )
}
