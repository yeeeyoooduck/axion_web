import { useCallback, useEffect, useMemo, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import type { AppDispatch, RootState } from '../store';
import {
  computeOpenPositionPnl,
  positionMarginUSDT,
  setAccountSnapshot,
  symbolToInstId,
  tradeRowToPosition,
} from '../store/demoAccountSlice';
import { ArrowUpRight, Wallet, Activity, LineChart } from 'lucide-react';
import { Link } from 'react-router-dom';
import { closeAccountTrade, fetchAccountTradesHistory, fetchCandlesRecent } from '../api';
import { FIXED_BAR } from '../market';

const MARK_PRICE_POLL_MS = 3_000;

function formatUsd(n: number, digits = 2): string {
  return n.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function pnlClass(pnl: number | null): string {
  if (pnl == null) return 'text-[var(--color-text-muted)]';
  if (pnl > 0) return 'text-[var(--color-brand-green)] font-bold';
  if (pnl < 0) return 'text-red-600 font-bold';
  return 'text-[var(--color-text-muted)]';
}

export function DashboardOverview() {
  const dispatch = useDispatch<AppDispatch>();
  const { balanceUSDT, positions } = useSelector((state: RootState) => state.demoAccount);
  const [closingTradeId, setClosingTradeId] = useState<number | null>(null);
  const [closeError, setCloseError] = useState<string | null>(null);
  const [markPrices, setMarkPrices] = useState<Record<string, number>>({});

  const openPositions = useMemo(
    () => positions.filter((p) => p.status === 'open'),
    [positions],
  );

  const activePositions = openPositions.length;
  const totalInvested = openPositions.reduce((sum, pos) => sum + positionMarginUSDT(pos), 0);

  const loadMarkPrices = useCallback(async () => {
    const symbols = [...new Set(openPositions.map((p) => p.symbol))];
    if (symbols.length === 0) {
      setMarkPrices({});
      return;
    }
    const entries = await Promise.all(
      symbols.map(async (symbol) => {
        try {
          const instId = symbolToInstId(symbol);
          const candles = await fetchCandlesRecent(instId, FIXED_BAR, 1, true);
          const price = candles.at(-1)?.close;
          return [symbol, price] as const;
        } catch {
          return [symbol, undefined] as const;
        }
      }),
    );
    setMarkPrices((prev) => {
      const next = { ...prev };
      for (const [symbol, price] of entries) {
        if (price != null && Number.isFinite(price)) next[symbol] = price;
      }
      return next;
    });
  }, [openPositions]);

  useEffect(() => {
    void loadMarkPrices();
    if (openPositions.length === 0) return undefined;
    const timer = window.setInterval(() => void loadMarkPrices(), MARK_PRICE_POLL_MS);
    return () => window.clearInterval(timer);
  }, [loadMarkPrices, openPositions.length]);

  const handleCloseTrade = async (tradeId: number, symbol: string, fallbackPrice: number) => {
    setClosingTradeId(tradeId);
    setCloseError(null);
    try {
      const mark = markPrices[symbol];
      let closePrice = mark;
      if (closePrice == null) {
        const instId = symbolToInstId(symbol);
        const candles = await fetchCandlesRecent(instId, FIXED_BAR, 1, true);
        closePrice = candles.at(-1)?.close ?? fallbackPrice;
      }
      const [summary, closed] = await Promise.all([
        closeAccountTrade(tradeId, closePrice),
        fetchAccountTradesHistory('closed', 500),
      ]);
      dispatch(
        setAccountSnapshot({
          balanceUSDT: summary.balance_usdt,
          positions: summary.open_positions.map(tradeRowToPosition),
          closedTrades: closed.map(tradeRowToPosition),
        }),
      );
    } catch (e) {
      setCloseError(e instanceof Error ? e.message : 'Не удалось закрыть позицию');
    } finally {
      setClosingTradeId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="bg-white p-6 rounded-3xl border border-[var(--color-border)] shadow-sm relative overflow-hidden">
          <div className="text-[var(--color-text-muted)] text-sm font-medium mb-2 flex items-center gap-2">
            <Wallet size={16} /> Демо-баланс
          </div>
          <div className="text-4xl font-black">${formatUsd(balanceUSDT)}</div>
          <div className="mt-4 text-sm text-[var(--color-text-muted)] font-medium">
            Демо-счёт USDT
          </div>
          <div className="absolute -right-6 -bottom-6 text-gray-50 opacity-50">
            <Wallet size={120} />
          </div>
        </div>

        <div className="bg-white p-6 rounded-3xl border border-[var(--color-border)] shadow-sm relative overflow-hidden">
          <div className="text-[var(--color-text-muted)] text-sm font-medium mb-2 flex items-center gap-2">
            <Activity size={16} /> В позициях
          </div>
          <div className="text-4xl font-black">${formatUsd(totalInvested)}</div>
          <div className="mt-4 text-sm text-[var(--color-text-muted)] flex items-center gap-1 font-medium">
            Демо-позиций: {activePositions}
          </div>
        </div>

        <div className="bg-[var(--color-brand-blue)] text-white p-6 rounded-3xl shadow-md relative overflow-hidden flex flex-col justify-between">
          <div>
            <div className="text-white/80 text-sm font-medium mb-2">Начать торговлю</div>
            <div className="text-xl font-bold">ИИ-Сигналы готовы к отработке</div>
          </div>
          <Link
            to="/dashboard/trade"
            className="mt-6 bg-white text-[var(--color-brand-blue)] py-3 px-4 rounded-xl font-bold text-center flex items-center justify-center gap-2 hover:bg-gray-50 transition-colors"
          >
            Перейти к графику <ArrowUpRight size={18} />
          </Link>

          <div className="absolute -right-4 top-4 text-white/10">
            <LineChart size={100} />
          </div>
        </div>
      </div>

      <div className="bg-white rounded-3xl border border-[var(--color-border)] shadow-sm overflow-hidden">
        <div className="p-6 border-b border-[var(--color-border)] flex items-center justify-between">
          <h2 className="text-xl font-bold">Активные позиции</h2>
        </div>
        {closeError && (
          <div className="mx-6 mt-4 rounded-xl border border-red-200 bg-red-50 text-red-700 text-sm px-3 py-2">
            {closeError}
          </div>
        )}

        {openPositions.length > 0 ? (
          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead className="bg-[#F8F9FA] text-[var(--color-text-muted)] text-sm">
                <tr>
                  <th className="p-4 font-medium">Актив</th>
                  <th className="p-4 font-medium">Тип</th>
                  <th className="p-4 font-medium">Ставка</th>
                  <th className="p-4 font-medium">Плечо</th>
                  <th className="p-4 font-medium">Цена входа</th>
                  <th className="p-4 font-medium">Цена закрытия</th>
                  <th className="p-4 font-medium">P/L</th>
                  <th className="p-4 font-medium">Действие</th>
                </tr>
              </thead>
              <tbody>
                {openPositions.map((pos) => {
                  const mark = markPrices[pos.symbol];
                  const pnl =
                    mark != null ? computeOpenPositionPnl(pos, mark) : null;
                  return (
                    <tr
                      key={pos.id}
                      className="border-b border-[var(--color-border)] last:border-0 hover:bg-gray-50"
                    >
                      <td className="p-4 font-bold">{pos.symbol}</td>
                      <td className="p-4">
                        <span
                          className={`px-2 py-1 rounded-md text-xs font-bold ${
                            pos.type === 'long'
                              ? 'bg-green-100 text-green-700'
                              : 'bg-red-100 text-red-700'
                          }`}
                        >
                          {pos.type.toUpperCase()}
                        </span>
                      </td>
                      <td className="p-4 font-medium tabular-nums">
                        ${formatUsd(positionMarginUSDT(pos))}
                      </td>
                      <td className="p-4">{pos.leverage}x</td>
                      <td className="p-4 tabular-nums">${formatUsd(pos.entryPrice)}</td>
                      <td className="p-4 tabular-nums font-medium">
                        {mark != null ? (
                          `$${formatUsd(mark)}`
                        ) : (
                          <span className="text-[var(--color-text-muted)]">…</span>
                        )}
                      </td>
                      <td className={`p-4 tabular-nums ${pnlClass(pnl?.pnlUSDT ?? null)}`}>
                        {pnl != null ? (
                          <div>
                            <div>
                              {pnl.pnlUSDT >= 0 ? '+' : ''}${formatUsd(pnl.pnlUSDT)}
                            </div>
                            <div className="text-xs font-semibold opacity-90">
                              {pnl.pnlPct >= 0 ? '+' : ''}
                              {pnl.pnlPct.toFixed(2)}% к марже
                            </div>
                          </div>
                        ) : (
                          '—'
                        )}
                      </td>
                      <td className="p-4">
                        <button
                          type="button"
                          onClick={() =>
                            void handleCloseTrade(
                              pos.id,
                              pos.symbol,
                              mark ?? pos.entryPrice,
                            )
                          }
                          disabled={closingTradeId === pos.id}
                          className="px-3 py-1.5 rounded-lg text-xs font-bold bg-red-500 text-white hover:bg-red-600 disabled:opacity-50"
                        >
                          {closingTradeId === pos.id ? 'Закрытие…' : 'Закрыть'}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="p-12 text-center text-[var(--color-text-muted)]">
            <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-gray-100 mb-4">
              <Activity size={24} className="text-gray-400" />
            </div>
            <p className="font-medium">У вас пока нет открытых позиций</p>
            <Link
              to="/dashboard/trade"
              className="text-[var(--color-brand-blue)] mt-2 inline-block font-medium hover:underline"
            >
              Открыть первую сделку
            </Link>
          </div>
        )}
      </div>
    </div>
  );
}
