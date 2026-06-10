import { useEffect, useState } from 'react';
import { fetchPublicSignalStats, type PnlSummaryResponse } from '../api';
import { FIXED_BAR } from '../market';

function formatWinRate(summary: PnlSummaryResponse): string {
  if (summary.closed_trades <= 0) return '—';
  return `${((summary.wins / summary.closed_trades) * 100).toFixed(1)}`;
}

export function BotPerformanceStats() {
  const [summary, setSummary] = useState<PnlSummaryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      setLoading(true);
      setError(false);
      try {
        const data = await fetchPublicSignalStats();
        if (!cancelled) setSummary(data);
      } catch {
        if (!cancelled) setError(true);
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  const winRate = summary ? formatWinRate(summary) : null;
  const trades =
    summary && summary.closed_trades > 0
      ? summary.closed_trades.toLocaleString('ru-RU')
      : null;
  const compound =
    summary && summary.closed_trades > 0
      ? `${summary.compound_pct >= 0 ? '+' : ''}${summary.compound_pct.toFixed(2)}%`
      : null;

  return (
    <section id="stats" className="py-24 bg-[#F8F9FA]">
      <div className="max-w-7xl mx-auto px-4">
        <div className="text-center mb-6">
          <h2 className="text-4xl font-black mb-4">Показатели эффективности бота</h2>
          <div className="w-24 h-1 bg-[var(--color-brand-green)] mx-auto rounded-full mb-4" />
          <p className="text-sm text-[var(--color-text-muted)] max-w-xl mx-auto">
            Бэктест сигналов BTC-USDT ({FIXED_BAR}) на накопленной истории.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="bg-white rounded-[2rem] p-10 border border-[var(--color-border)] shadow-sm flex flex-col items-center justify-center text-center min-h-[200px]">
            {loading ? (
              <p className="text-[var(--color-text-muted)] text-sm">Загрузка…</p>
            ) : error || winRate === '—' ? (
              <>
                <div className="text-4xl font-black text-[var(--color-text-muted)] mb-4">н/д</div>
                <p className="text-[var(--color-text-muted)] font-medium text-sm">
                  {error
                    ? 'Не удалось загрузить статистику'
                    : 'Недостаточно закрытых сигналов в истории'}
                </p>
              </>
            ) : (
              <>
                <div className="text-[var(--color-brand-blue)] font-black text-6xl md:text-7xl mb-4">
                  {winRate}
                  <span className="text-4xl">%</span>
                </div>
                <p className="text-[var(--color-text-muted)] font-medium">успешных сигналов</p>
                {summary && (
                  <p className="text-[10px] text-[var(--color-text-muted)] mt-2">
                    {summary.wins} из {summary.closed_trades} сделок
                  </p>
                )}
              </>
            )}
          </div>

          <div className="bg-white rounded-[2rem] p-10 border border-[var(--color-border)] shadow-sm flex flex-col items-center justify-center text-center min-h-[200px]">
            {loading ? (
              <p className="text-[var(--color-text-muted)] text-sm">Загрузка…</p>
            ) : error || !trades ? (
              <>
                <div className="text-4xl font-black text-[var(--color-text-muted)] mb-4">н/д</div>
                <p className="text-[var(--color-text-muted)] font-medium text-sm">
                  Оценённых сигналов в истории
                </p>
              </>
            ) : (
              <>
                <div className="text-[var(--color-text-dark)] font-black text-6xl md:text-7xl mb-4">
                  {trades}
                </div>
                <p className="text-[var(--color-text-muted)] font-medium">оценённых сигналов</p>
              </>
            )}
          </div>

          <div className="bg-[var(--color-brand-blue)] text-white rounded-[2rem] p-10 shadow-md flex flex-col items-center justify-center text-center min-h-[200px]">
            {loading ? (
              <p className="text-blue-100 text-sm">Загрузка…</p>
            ) : error || !compound ? (
              <>
                <div className="font-black text-4xl mb-4">1 ч</div>
                <p className="text-blue-100 font-medium text-sm">горизонт одного сигнала</p>
              </>
            ) : (
              <>
                <div className="font-black text-5xl md:text-6xl mb-2 tracking-tight">{compound}</div>
                <p className="text-blue-100 font-medium text-sm mb-2">суммарный P/L (сложный %)</p>
                <p className="text-blue-200/90 text-xs">горизонт сигнала — 1 час ({FIXED_BAR})</p>
              </>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
