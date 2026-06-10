import { useCallback, useEffect, useState } from 'react';
import { useDispatch, useSelector } from 'react-redux';
import type { AppDispatch, RootState } from '../store';
import { setAccountSnapshot, tradeRowToPosition } from '../store/demoAccountSlice';
import { PriceChart } from '../PriceChart';
import { SignalPanel } from '../components/SignalPanel';
import { AiNewsFeed } from '../components/AiNewsFeed';
import {
  fetchCandlesRecent,
  openAccountTrade,
  setAutoTradingConfig,
  fetchSignal,
  triggerCollect,
  type CandleRow,
  type SignalResponse,
} from '../api';
import {
  CHART_CANDLE_LIMIT,
  CHART_VISIBLE_BARS,
  FIXED_BAR,
  FIXED_INST_ID,
} from '../market';

const DISPLAY_SYMBOL = FIXED_INST_ID.replace('-', '');
const CHART_REFRESH_MS = 3_000;
const normalizeSymbol = (value: string) => value.replace(/[^a-z0-9]/gi, '').toUpperCase();

export function TradingPage() {
  const dispatch = useDispatch<AppDispatch>();
  const balance = useSelector((state: RootState) => state.demoAccount.balanceUSDT);
  const positions = useSelector((state: RootState) => state.demoAccount.positions);
  const autoTrading = useSelector((state: RootState) => state.demoAccount.autoTradingEnabled);
  const autoTradeStakeUSDT = useSelector((state: RootState) => state.demoAccount.autoTradeStakeUSDT);
  const autoTradeLeverage = useSelector((state: RootState) => state.demoAccount.autoTradeLeverage);

  const [stakeUSDT, setStakeUSDT] = useState(String(autoTradeStakeUSDT || 1000));
  const [leverage, setLeverage] = useState(String(autoTradeLeverage || 10));
  const [candles, setCandles] = useState<CandleRow[]>([]);
  const [signal, setSignal] = useState<SignalResponse | null>(null);
  const [showMyStakes, setShowMyStakes] = useState(true);
  const [loading, setLoading] = useState(true);
  const [signalLoading, setSignalLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tradeNotice, setTradeNotice] = useState<{
    type: 'success' | 'error';
    text: string;
  } | null>(null);
  const [currentPrice, setCurrentPrice] = useState<number | null>(null);

  const loadMarketData = useCallback(async (opts?: { silent?: boolean }) => {
    const silent = opts?.silent ?? false;
    if (!silent) setRefreshing(true);
    if (!silent) setSignalLoading(true);
    try {
      setError(null);
      const [rows, sig] = await Promise.all([
        fetchCandlesRecent(FIXED_INST_ID, FIXED_BAR, CHART_CANDLE_LIMIT),
        fetchSignal(FIXED_INST_ID, FIXED_BAR),
      ]);
      setCandles(rows);
      setSignal(sig);
      if (rows.length > 0) {
        setCurrentPrice(rows[rows.length - 1].close);
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось загрузить данные');
    } finally {
      setLoading(false);
      setSignalLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    void loadMarketData();
    const timer = window.setInterval(() => {
      void loadMarketData({ silent: true });
    }, CHART_REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [loadMarketData]);

  useEffect(() => {
    if (!autoTrading) return;
    if (Number.isFinite(autoTradeStakeUSDT) && autoTradeStakeUSDT > 0) {
      setStakeUSDT(String(autoTradeStakeUSDT));
    }
    if (Number.isFinite(autoTradeLeverage) && autoTradeLeverage > 0) {
      setLeverage(String(autoTradeLeverage));
    }
  }, [autoTradeLeverage, autoTradeStakeUSDT, autoTrading]);

  useEffect(() => {
    if (!tradeNotice) return;
    const timer = window.setTimeout(() => setTradeNotice(null), 3200);
    return () => window.clearTimeout(timer);
  }, [tradeNotice]);

  const handleRefresh = async () => {
    setRefreshing(true);
    setSignalLoading(true);
    setError(null);
    try {
      await triggerCollect();
      await loadMarketData({ silent: true });
      window.setTimeout(() => void loadMarketData({ silent: true }), 5000);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Не удалось обновить данные');
      setRefreshing(false);
      setSignalLoading(false);
    }
  };

  const handleOpenPosition = async (type: 'long' | 'short') => {
    const price = currentPrice ?? candles[candles.length - 1]?.close;
    if (price == null) return;
    const margin = parseFloat(stakeUSDT);
    const lev = parseInt(leverage, 10);
    if (!Number.isFinite(margin) || margin <= 0 || !Number.isFinite(lev) || lev < 1) return;
    if (margin * lev > balance) {
      setTradeNotice({
        type: 'error',
        text: 'Сделка не открыта: итоговый объём с плечом превышает доступный баланс',
      });
      return;
    }
    try {
      const summary = await openAccountTrade({
        symbol: DISPLAY_SYMBOL,
        side: type,
        stake_usdt: margin,
        leverage: lev,
        entry_price: price,
      });
      dispatch(
        setAccountSnapshot({
          balanceUSDT: summary.balance_usdt,
          positions: summary.open_positions.map(tradeRowToPosition),
        }),
      );
      setTradeNotice({
        type: 'success',
        text: `Сделка ${type === 'long' ? 'LONG' : 'SHORT'} успешно открыта`,
      });
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Не удалось открыть сделку';
      if (msg.toLowerCase().includes('insufficient balance')) {
        setTradeNotice({
          type: 'error',
          text: msg.toLowerCase().includes('leveraged notional')
            ? 'Сделка не открыта: итоговый объём с плечом превышает баланс'
            : 'Сделка не открыта: недостаточно средств на балансе',
        });
      } else {
        setTradeNotice({
          type: 'error',
          text: 'Сделка не открыта. Проверьте параметры и попробуйте снова',
        });
      }
      setError(msg);
    }
  };

  const stakeNum = parseFloat(stakeUSDT);
  const levNum = parseInt(leverage, 10);
  const priceForPreview = currentPrice ?? candles[candles.length - 1]?.close ?? null;
  const marginPreview = Number.isFinite(stakeNum) && stakeNum > 0 ? stakeNum : null;
  const notionalPreview =
    marginPreview != null && Number.isFinite(levNum) && levNum > 0
      ? marginPreview * levNum
      : null;
  const btcPreview =
    notionalPreview != null && priceForPreview != null && priceForPreview > 0
      ? notionalPreview / priceForPreview
      : null;

  const priceLabel =
    currentPrice != null
      ? `$${currentPrice.toLocaleString(undefined, { maximumFractionDigits: 2 })}`
      : '—';

  const chartPositions = positions.filter(
    (p) =>
      p.status === 'open' &&
      normalizeSymbol(p.symbol) === normalizeSymbol(DISPLAY_SYMBOL),
  );

  return (
    <div className="min-h-0 flex flex-col lg:flex-row gap-4 lg:h-full max-lg:pb-4">
      {tradeNotice && (
        <div className="fixed top-20 right-4 z-50">
          <div
            className={`px-4 py-3 rounded-xl shadow-lg border text-sm font-medium ${
              tradeNotice.type === 'success'
                ? 'bg-green-50 text-green-700 border-green-200'
                : 'bg-red-50 text-red-700 border-red-200'
            }`}
          >
            {tradeNotice.text}
          </div>
        </div>
      )}
      <div className="flex-1 min-w-0 min-h-0 max-lg:flex-none max-lg:shrink-0 bg-white rounded-3xl border border-[var(--color-border)] shadow-sm flex flex-col overflow-hidden">
        <div className="p-3 border-b border-[var(--color-border)] flex flex-wrap items-center justify-between gap-3 shrink-0">
          <div className="flex items-center gap-3">
            <h2 className="text-lg font-bold">{DISPLAY_SYMBOL}</h2>
            <span className="text-xl font-black text-[var(--color-brand-green)]">
              {priceLabel}
            </span>
            {candles.length > 0 && (
              <span className="text-xs text-[var(--color-text-muted)]">
                {candles.length} свечей · {FIXED_BAR}
              </span>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setShowMyStakes((v) => !v)}
              className={`px-3 py-1.5 text-xs font-medium rounded-lg border transition-colors ${
                showMyStakes
                  ? 'bg-[#EEF2FF] border-blue-200 text-[var(--color-brand-blue)]'
                  : 'bg-white border-[var(--color-border)] text-[var(--color-text-muted)]'
              }`}
            >
              {showMyStakes ? 'Скрыть мои ставки' : 'Показать мои ставки'}
            </button>
            <div className="flex gap-1 mr-1">
              {['1m', '5m', '15m', '1H', '4H', '1D'].map((tf) => (
                <button
                  key={tf}
                  type="button"
                  disabled={tf !== FIXED_BAR}
                  title={tf !== FIXED_BAR ? 'Пока доступен только 1H' : undefined}
                  className={`px-2.5 py-1 text-xs font-medium rounded-lg transition-colors ${
                    tf === FIXED_BAR
                      ? 'bg-[var(--color-brand-blue)] text-white'
                      : 'text-[var(--color-text-muted)] opacity-50 cursor-not-allowed'
                  }`}
                >
                  {tf}
                </button>
              ))}
            </div>
            <button
              type="button"
              onClick={() => void handleRefresh()}
              disabled={refreshing}
              className="px-4 py-1.5 text-sm font-medium rounded-lg bg-[var(--color-brand-blue)] text-white hover:opacity-90 disabled:opacity-50 shadow-sm shadow-blue-500/20"
            >
              {refreshing ? 'Обновление…' : 'Обновить'}
            </button>
          </div>
        </div>

        {error && (
          <div className="mx-3 mt-2 px-3 py-2 text-sm text-red-700 bg-red-50 border border-red-200 rounded-xl shrink-0">
            {error}
          </div>
        )}

        <div className="flex-1 min-h-0 p-3 max-h-[58vh] lg:max-h-none">
          <div className="h-full min-h-[220px] rounded-xl overflow-hidden border border-[var(--color-border)] bg-[#f8f9fa]">
            <PriceChart
              candles={candles}
              positions={chartPositions}
              showPositionMarkers={showMyStakes}
              loading={loading}
              fill
              theme="light"
              initialVisibleBars={CHART_VISIBLE_BARS}
            />
          </div>
        </div>
      </div>

      <div className="w-full lg:w-72 shrink-0 flex flex-col gap-3 min-h-0 lg:h-full lg:max-h-full lg:overflow-y-auto lg:overscroll-y-contain">
        <div className="bg-white p-4 rounded-2xl border border-[var(--color-border)] shadow-sm shrink-0">
          <h3 className="font-bold text-sm mb-3">Открытие сделки</h3>

          <div className="flex items-center justify-between gap-3 mb-4 pb-3 border-b border-[var(--color-border)]">
            <div className="min-w-0">
              <div className="text-sm font-bold text-[var(--color-text-dark)]">
                Автоторговля
              </div>
              <p className="text-[10px] text-[var(--color-text-muted)] leading-snug mt-0.5">
                {autoTrading
                  ? 'Демо-сделки по сигналу LSTM'
                  : 'Ручное открытие позиций'}
              </p>
            </div>
            <button
              type="button"
              role="switch"
              aria-checked={autoTrading}
              aria-label="Автоторговля"
              onClick={async () => {
                const next = !autoTrading;
                const stake = parseFloat(stakeUSDT);
                const lev = parseInt(leverage, 10);
                try {
                  const summary = await setAutoTradingConfig({
                    enabled: next,
                    stake_usdt: Number.isFinite(stake) && stake > 0 ? stake : undefined,
                    leverage: Number.isFinite(lev) && lev > 0 ? lev : undefined,
                  });
                  dispatch(
                    setAccountSnapshot({
                      balanceUSDT: summary.balance_usdt,
                      positions: summary.open_positions.map(tradeRowToPosition),
                      autoTradingEnabled: summary.auto_trading_enabled,
                      autoTradeStakeUSDT: summary.auto_trade_stake_usdt,
                      autoTradeLeverage: summary.auto_trade_leverage,
                    }),
                  );
                } catch (e) {
                  setError(e instanceof Error ? e.message : 'Не удалось переключить автоторговлю');
                }
              }}
              className={`relative shrink-0 w-11 h-6 rounded-full transition-colors ${
                autoTrading ? 'bg-[var(--color-brand-blue)]' : 'bg-gray-300'
              }`}
            >
              <span
                className={`absolute top-0.5 left-0.5 w-5 h-5 rounded-full bg-white shadow transition-transform ${
                  autoTrading ? 'translate-x-5' : 'translate-x-0'
                }`}
              />
            </button>
          </div>

          <div className="space-y-3 mb-4">
            <div>
              <label className="text-xs font-medium text-[var(--color-text-muted)] mb-1 block">
                Сумма ставки (USDT)
              </label>
              <div className="relative">
                <span className="absolute left-3 top-1/2 -translate-y-1/2 text-sm font-medium text-[var(--color-text-muted)]">
                  $
                </span>
                <input
                  type="number"
                  min={1}
                  step={10}
                  value={stakeUSDT}
                  onChange={(e) => setStakeUSDT(e.target.value)}
                  className="w-full bg-[#F8F9FA] border border-[var(--color-border)] rounded-xl py-2 pl-7 pr-3 text-sm font-medium outline-none focus:border-[var(--color-brand-blue)] focus:ring-1 focus:ring-[var(--color-brand-blue)] tabular-nums"
                />
              </div>
              {marginPreview != null && (
                <p className="text-[10px] text-[var(--color-text-muted)] mt-1.5 leading-snug">
                  Маржа{' '}
                  <strong className="text-[var(--color-text-dark)]">
                    ${marginPreview.toLocaleString()}
                  </strong>
                  {notionalPreview != null && (
                    <>
                      {' '}
                      · объём{' '}
                      <strong className="text-[var(--color-text-dark)]">
                        ${notionalPreview.toLocaleString(undefined, { maximumFractionDigits: 0 })}
                      </strong>
                    </>
                  )}
                  {btcPreview != null && (
                    <>
                      {' '}
                      · ≈{' '}
                      <strong className="text-[var(--color-text-dark)]">
                        {btcPreview.toLocaleString(undefined, {
                          minimumFractionDigits: 4,
                          maximumFractionDigits: 4,
                        })}{' '}
                        BTC
                      </strong>
                    </>
                  )}
                </p>
              )}
            </div>

            <div>
              <label className="text-xs font-medium text-[var(--color-text-muted)] mb-1 block flex justify-between">
                <span>Плечо</span>
                <span className="text-[var(--color-brand-blue)]">{leverage}x</span>
              </label>
              <input
                type="range"
                min="1"
                max="100"
                value={leverage}
                onChange={(e) => setLeverage(e.target.value)}
                className="w-full accent-[var(--color-brand-blue)]"
              />
            </div>

            <div className="flex justify-between items-center text-xs">
              <span className="text-[var(--color-text-muted)]">Доступно:</span>
              <span className="font-bold">
                $
                {balance.toLocaleString(undefined, {
                  minimumFractionDigits: 2,
                  maximumFractionDigits: 2,
                })}
              </span>
            </div>
          </div>

          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => void handleOpenPosition('long')}
              disabled={currentPrice == null || autoTrading}
              title={autoTrading ? 'Отключите автоторговлю для ручной сделки' : undefined}
              className="flex-1 bg-[var(--color-brand-green)] hover:bg-green-600 text-white py-2.5 rounded-xl text-sm font-bold transition-colors disabled:opacity-50"
            >
              Buy / Long
            </button>
            <button
              type="button"
              onClick={() => void handleOpenPosition('short')}
              disabled={currentPrice == null || autoTrading}
              title={autoTrading ? 'Отключите автоторговлю для ручной сделки' : undefined}
              className="flex-1 bg-red-500 hover:bg-red-600 text-white py-2.5 rounded-xl text-sm font-bold transition-colors disabled:opacity-50"
            >
              Sell / Short
            </button>
          </div>
        </div>

        <div className="shrink-0">
          <SignalPanel signal={signal} loading={signalLoading} />
        </div>

        <div className="lg:flex-1 lg:min-h-[12rem] flex flex-col shrink-0">
          <AiNewsFeed />
        </div>
      </div>
    </div>
  );
}
