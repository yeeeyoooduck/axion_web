import { useCallback, useEffect, useState } from 'react';
import {
  fetchPredictionsHistory,
  fetchPredictionsPnlSummary,
  type PnlSummaryResponse,
  type SignalHistoryRow,
} from '../../api';
import {
  FIXED_BAR,
  FIXED_INST_ID,
  formatDisplayDateTime,
  PNL_SKIP_FIRST_SIGNALS,
} from '../../market';
import { displayReasonSummary } from '../../utils/signalReason';

const PAGE_SIZE = 50;

function sideBadge(side: string) {
  const s = side.toUpperCase();
  if (s === 'LONG') return 'bg-green-100 text-green-700';
  if (s === 'SHORT') return 'bg-red-100 text-red-700';
  return 'bg-gray-100 text-gray-600';
}

function sideLabel(side: string) {
  const s = side.toUpperCase();
  if (s === 'LONG') return 'Long';
  if (s === 'SHORT') return 'Short';
  return 'Нет входа';
}

function outcomeLabel(status: SignalHistoryRow['outcome_status']) {
  switch (status) {
    case 'settled':
      return 'Закрыто';
    case 'pending':
      return 'Ожидание';
    case 'no_trade':
      return 'Без сделки';
    case 'missing_entry':
      return 'Нет входа';
    default:
      return status;
  }
}

function formatPct(pct: number | null | undefined): string {
  if (pct == null || Number.isNaN(pct)) return '—';
  const sign = pct > 0 ? '+' : '';
  return `${sign}${pct.toFixed(2)}%`;
}

function profitClass(pct: number | null | undefined): string {
  if (pct == null) return 'text-[var(--color-text-muted)]';
  if (pct > 0) return 'text-[var(--color-brand-green)] font-bold';
  if (pct < 0) return 'text-red-600 font-bold';
  return 'text-[var(--color-text-muted)]';
}

export function SignalsHistoryTab() {
  const [rows, setRows] = useState<SignalHistoryRow[]>([]);
  const [total, setTotal] = useState(0);
  const [summary, setSummary] = useState<PnlSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadInitial = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [page, pnl] = await Promise.all([
        fetchPredictionsHistory(FIXED_INST_ID, FIXED_BAR, PAGE_SIZE, 0),
        fetchPredictionsPnlSummary(FIXED_INST_ID, FIXED_BAR, PNL_SKIP_FIRST_SIGNALS),
      ]);
      setRows(page.items);
      setTotal(page.total);
      setSummary(pnl);
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Ошибка загрузки';
      setError(
        msg.includes('401')
          ? 'Сессия истекла — выйдите и войдите снова. История сигналов доступна только после входа.'
          : msg,
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadInitial();
  }, [loadInitial]);

  const loadMore = async () => {
    if (loadingMore || rows.length >= total) return;
    setLoadingMore(true);
    try {
      const page = await fetchPredictionsHistory(
        FIXED_INST_ID,
        FIXED_BAR,
        PAGE_SIZE,
        rows.length,
      );
      setRows((prev) => [...prev, ...page.items]);
      setTotal(page.total);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Ошибка загрузки');
    } finally {
      setLoadingMore(false);
    }
  };

  if (loading) {
    return <p className="text-sm text-[var(--color-text-muted)]">Загрузка истории сигналов…</p>;
  }

  if (error) {
    return (
      <div className="rounded-xl bg-red-50 border border-red-200 text-red-700 text-sm px-4 py-3">
        {error}
      </div>
    );
  }

  const compound = summary?.compound_pct ?? 0;
  const compoundPos = compound >= 0;

  return (
    <div className="space-y-6">
      <p className="text-sm text-[var(--color-text-muted)]">
        Сигналы бота по {FIXED_INST_ID}, {FIXED_BAR}. P/L — по следующей свече.
      </p>

      {summary && (
        <div className="grid grid-cols-2 lg:grid-cols-3 gap-3">
          <div className="rounded-2xl border border-[var(--color-border)] bg-[#F0F4F8] p-4 col-span-2 lg:col-span-1">
            <div className="text-[10px] font-semibold uppercase tracking-wide text-[var(--color-text-muted)] mb-1">
              Суммарный P/L
            </div>
            <div
              className={`text-2xl font-black tabular-nums ${
                compoundPos ? 'text-[var(--color-brand-green)]' : 'text-red-600'
              }`}
            >
              {compound >= 0 ? '+' : ''}
              {compound.toFixed(2)}%
            </div>
            <div className="text-[10px] text-[var(--color-text-muted)] mt-1">сложный процент</div>
          </div>
          <div className="rounded-2xl border border-[var(--color-border)] bg-white p-4">
            <div className="text-[10px] font-semibold uppercase tracking-wide text-[var(--color-text-muted)] mb-1">
              Сделок
            </div>
            <div className="text-xl font-bold tabular-nums">{summary.closed_trades}</div>
          </div>
          <div className="rounded-2xl border border-green-100 bg-green-50/50 p-4">
            <div className="text-[10px] font-semibold uppercase tracking-wide text-[var(--color-brand-green)] mb-1">
              В плюс
            </div>
            <div className="text-xl font-bold text-[var(--color-brand-green)] tabular-nums">
              {summary.wins}
            </div>
            {summary.closed_trades > 0 && (
              <div className="text-[10px] text-[var(--color-text-muted)] mt-1">
                {((summary.wins / summary.closed_trades) * 100).toFixed(1)}% win rate
              </div>
            )}
          </div>
        </div>
      )}

      <div className="overflow-x-auto rounded-2xl border border-[var(--color-border)] bg-white">
        <table className="w-full text-left text-sm min-w-[900px]">
          <thead className="bg-[#F8F9FA] text-[var(--color-text-muted)] text-xs uppercase tracking-wide">
            <tr>
              <th className="p-3 font-semibold">Свеча</th>
              <th className="p-3 font-semibold">Сигнал</th>
              <th className="p-3 font-semibold">Вход</th>
              <th className="p-3 font-semibold">Выход</th>
              <th className="p-3 font-semibold">P/L</th>
              <th className="p-3 font-semibold">Статус</th>
              <th className="p-3 font-semibold">LSTM</th>
              <th className="p-3 font-semibold min-w-[200px]">Причина</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const logic = displayReasonSummary(row.reason);
              return (
                <tr
                  key={row.id}
                  className="border-t border-[var(--color-border)] hover:bg-[#F8F9FA]/80 align-top"
                >
                  <td className="p-3 text-[var(--color-text-muted)] whitespace-nowrap">
                    {formatDisplayDateTime(row.ts)}
                  </td>
                  <td className="p-3">
                    <span
                      className={`inline-block px-2 py-0.5 rounded-md text-xs font-bold ${sideBadge(row.side)}`}
                    >
                      {sideLabel(row.side)}
                    </span>
                  </td>
                  <td className="p-3 tabular-nums whitespace-nowrap">
                    {row.entry_close != null ? `$${row.entry_close.toLocaleString()}` : '—'}
                  </td>
                  <td className="p-3 tabular-nums whitespace-nowrap">
                    {row.exit_close != null ? `$${row.exit_close.toLocaleString()}` : '—'}
                  </td>
                  <td className={`p-3 tabular-nums whitespace-nowrap ${profitClass(row.profit_pct)}`}>
                    {formatPct(row.profit_pct)}
                  </td>
                  <td className="p-3 text-xs text-[var(--color-text-muted)] whitespace-nowrap">
                    {outcomeLabel(row.outcome_status)}
                  </td>
                  <td className="p-3 text-xs whitespace-nowrap">
                    {row.confidence != null && (
                      <span className="text-[var(--color-brand-blue)] font-medium">
                        {(row.confidence * 100).toFixed(0)}%
                      </span>
                    )}
                    {row.predicted_close != null && (
                      <div className="text-[var(--color-text-muted)] tabular-nums">
                        → ${row.predicted_close.toLocaleString(undefined, { maximumFractionDigits: 0 })}
                      </div>
                    )}
                    {row.directional_ok != null && (
                      <div
                        className={
                          row.directional_ok ? 'text-[var(--color-brand-green)]' : 'text-red-500'
                        }
                      >
                        {row.directional_ok ? '✓ направление' : '✗ направление'}
                      </div>
                    )}
                  </td>
                  <td className="p-3 text-xs text-[var(--color-text-muted)] max-w-xs leading-snug">
                    <span title={row.reason}>{logic}</span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-[var(--color-text-muted)]">
        <span>
          Показано {rows.length} из {total}
        </span>
        {rows.length < total && (
          <button
            type="button"
            onClick={() => void loadMore()}
            disabled={loadingMore}
            className="px-4 py-2 rounded-xl bg-[var(--color-brand-blue)] text-white font-medium text-sm hover:opacity-90 disabled:opacity-50"
          >
            {loadingMore ? 'Загрузка…' : 'Загрузить ещё'}
          </button>
        )}
      </div>
    </div>
  );
}
