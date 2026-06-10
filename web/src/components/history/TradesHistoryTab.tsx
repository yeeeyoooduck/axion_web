import { useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import { Link } from 'react-router-dom';
import type { AppDispatch, RootState } from '../../store';
import { positionMarginUSDT, setAccountSnapshot, tradeRowToPosition } from '../../store/demoAccountSlice';
import { FIXED_BAR, formatDisplayDateTime } from '../../market';
import { closeAccountTrade, fetchAccountTradesHistory, fetchCandlesRecent } from '../../api';

export function TradesHistoryTab() {
  const dispatch = useDispatch<AppDispatch>();
  const { positions, closedTrades } = useSelector((state: RootState) => state.demoAccount);
  const [closingTradeId, setClosingTradeId] = useState<number | null>(null);
  const [closeError, setCloseError] = useState<string | null>(null);

  const toInstId = (symbol: string): string => {
    if (symbol.includes('-')) return symbol;
    if (symbol.endsWith('USDT')) return `${symbol.slice(0, -4)}-USDT`;
    return symbol;
  };

  const handleCloseTrade = async (tradeId: number, symbol: string, fallbackPrice: number) => {
    setClosingTradeId(tradeId);
    setCloseError(null);
    try {
      const instId = toInstId(symbol);
      const candles = await fetchCandlesRecent(instId, FIXED_BAR, 1);
      const closePrice = candles.at(-1)?.close ?? fallbackPrice;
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
      {positions.length > 0 ? (
        <div>
          <h3 className="text-sm font-bold mb-3">Открытые позиции</h3>
          {closeError && (
            <div className="mb-3 rounded-xl border border-red-200 bg-red-50 text-red-700 text-sm px-3 py-2">
              {closeError}
            </div>
          )}
          <div className="overflow-x-auto rounded-2xl border border-[var(--color-border)]">
            <table className="w-full text-left text-sm">
              <thead className="bg-[#F8F9FA] text-[var(--color-text-muted)]">
                <tr>
                  <th className="p-3 font-medium">Актив</th>
                  <th className="p-3 font-medium">Тип</th>
                  <th className="p-3 font-medium">Ставка</th>
                  <th className="p-3 font-medium">Плечо</th>
                  <th className="p-3 font-medium">Вход</th>
                  <th className="p-3 font-medium">Открыта</th>
                  <th className="p-3 font-medium">Действие</th>
                </tr>
              </thead>
              <tbody>
                {positions.map((pos) => (
                  <tr
                    key={pos.id}
                    className="border-t border-[var(--color-border)] hover:bg-gray-50"
                  >
                    <td className="p-3 font-bold">{pos.symbol}</td>
                    <td className="p-3">
                      <span
                        className={`px-2 py-0.5 rounded-md text-xs font-bold ${
                          pos.type === 'long'
                            ? 'bg-green-100 text-green-700'
                            : 'bg-red-100 text-red-700'
                        }`}
                      >
                        {pos.type.toUpperCase()}
                      </span>
                    </td>
                    <td className="p-3 tabular-nums">
                      ${positionMarginUSDT(pos).toLocaleString(undefined, { maximumFractionDigits: 2 })}
                    </td>
                    <td className="p-3">{pos.leverage}x</td>
                    <td className="p-3 tabular-nums">${pos.entryPrice.toLocaleString()}</td>
                    <td className="p-3 text-[var(--color-text-muted)]">
                      {formatDisplayDateTime(new Date(pos.openTime).toISOString())}
                    </td>
                    <td className="p-3">
                      <button
                        type="button"
                        onClick={() => void handleCloseTrade(pos.id, pos.symbol, pos.entryPrice)}
                        disabled={closingTradeId === pos.id}
                        className="px-3 py-1.5 rounded-lg text-xs font-bold bg-red-500 text-white hover:bg-red-600 disabled:opacity-50"
                      >
                        {closingTradeId === pos.id ? 'Закрытие…' : 'Закрыть'}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : null}

      {closedTrades.length > 0 ? (
        <div>
          <h3 className="text-sm font-bold mb-3">Завершённые сделки</h3>
          <div className="overflow-x-auto rounded-2xl border border-[var(--color-border)]">
            <table className="w-full text-left text-sm">
              <thead className="bg-[#F8F9FA] text-[var(--color-text-muted)]">
                <tr>
                  <th className="p-3 font-medium">Актив</th>
                  <th className="p-3 font-medium">Тип</th>
                  <th className="p-3 font-medium">Ставка</th>
                  <th className="p-3 font-medium">Вход</th>
                  <th className="p-3 font-medium">Выход</th>
                  <th className="p-3 font-medium">P/L</th>
                  <th className="p-3 font-medium">Открыта</th>
                  <th className="p-3 font-medium">Закрыта</th>
                </tr>
              </thead>
              <tbody>
                {closedTrades.map((pos) => (
                  <tr key={pos.id} className="border-t border-[var(--color-border)] hover:bg-gray-50">
                    <td className="p-3 font-bold">{pos.symbol}</td>
                    <td className="p-3">
                      <span
                        className={`px-2 py-0.5 rounded-md text-xs font-bold ${
                          pos.type === 'long'
                            ? 'bg-green-100 text-green-700'
                            : 'bg-red-100 text-red-700'
                        }`}
                      >
                        {pos.type.toUpperCase()}
                      </span>
                    </td>
                    <td className="p-3 tabular-nums">
                      ${positionMarginUSDT(pos).toLocaleString(undefined, { maximumFractionDigits: 2 })}
                    </td>
                    <td className="p-3 tabular-nums">${pos.entryPrice.toLocaleString()}</td>
                    <td className="p-3 tabular-nums">
                      {pos.closePrice != null ? `$${pos.closePrice.toLocaleString()}` : '—'}
                    </td>
                    <td
                      className={`p-3 tabular-nums font-medium ${
                        pos.pnlUSDT == null
                          ? 'text-[var(--color-text-muted)]'
                          : pos.pnlUSDT > 0
                            ? 'text-[var(--color-brand-green)]'
                            : pos.pnlUSDT < 0
                              ? 'text-red-600'
                              : 'text-[var(--color-text-muted)]'
                      }`}
                    >
                      {pos.pnlUSDT == null
                        ? '—'
                        : `${pos.pnlUSDT > 0 ? '+' : ''}$${pos.pnlUSDT.toLocaleString(undefined, {
                            maximumFractionDigits: 2,
                          })}`}
                    </td>
                    <td className="p-3 text-[var(--color-text-muted)]">
                      {formatDisplayDateTime(new Date(pos.openTime).toISOString())}
                    </td>
                    <td className="p-3 text-[var(--color-text-muted)]">
                      {pos.closeTime != null
                        ? formatDisplayDateTime(new Date(pos.closeTime).toISOString())
                        : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="rounded-2xl border border-dashed border-[var(--color-border)] bg-[#F8F9FA] p-10 text-center">
          <p className="font-medium text-[var(--color-text-dark)] mb-1">
            Завершённых сделок пока нет
          </p>
          <p className="text-sm text-[var(--color-text-muted)] mb-4">
            Откройте позицию на вкладке «Торговля» — после закрытия она появится в этом списке.
          </p>
          <Link
            to="/dashboard/trade"
            className="inline-flex px-4 py-2 rounded-xl bg-[var(--color-brand-blue)] text-white text-sm font-bold hover:opacity-90"
          >
            Перейти к торговле
          </Link>
        </div>
      )}
    </div>
  );
}
