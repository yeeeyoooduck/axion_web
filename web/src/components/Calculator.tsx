import { useEffect, useMemo, useState } from 'react';
import { fetchPublicSignalStats } from '../api';
import { FIXED_BAR, PNL_SKIP_FIRST_SIGNALS } from '../market';

const FALLBACK_TOTAL_RETURN = 0.1773;
const FALLBACK_HISTORY_MONTHS = 14;

export function Calculator() {
  const [initialAmount, setInitialAmount] = useState<number>(100000);
  const [monthlyAmount, setMonthlyAmount] = useState<number>(15000);
  const [months, setMonths] = useState<number>(12);
  const [totalReturnPct, setTotalReturnPct] = useState(FALLBACK_TOTAL_RETURN * 100);
  const [historyMonths, setHistoryMonths] = useState(FALLBACK_HISTORY_MONTHS);

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      try {
        const s = await fetchPublicSignalStats('BTC-USDT', FIXED_BAR, PNL_SKIP_FIRST_SIGNALS);
        if (cancelled || s.closed_trades <= 0) return;
        const histReturn =
          s.calculator_total_return_pct ?? s.compound_pct ?? FALLBACK_TOTAL_RETURN * 100;
        const histM =
          s.history_months_estimate ?? Math.max(12, Math.round(s.closed_trades / 40));
        setTotalReturnPct(histReturn);
        setHistoryMonths(histM);
      } catch {
        if (!cancelled) {
          setTotalReturnPct(FALLBACK_TOTAL_RETURN * 100);
          setHistoryMonths(FALLBACK_HISTORY_MONTHS);
        }
      }
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  const periodReturn = useMemo(() => {
    const full = totalReturnPct / 100;
    const ratio = Math.min(1.25, Math.max(0.15, months / historyMonths));
    return Math.pow(1 + full, ratio) - 1;
  }, [totalReturnPct, historyMonths, months]);

  const { simpleProfit, simpleTotal, compoundTotal, compoundProfit } = useMemo(() => {
    const contributed = initialAmount + monthlyAmount * months;
    const simpleProfitVal = contributed * periodReturn;
    const simpleTotalVal = contributed + simpleProfitVal;

    let compoundTotalVal = initialAmount;
    const monthlyFactor = Math.pow(1 + periodReturn, 1 / Math.max(months, 1));
    for (let i = 0; i < months; i++) {
      compoundTotalVal += monthlyAmount;
      compoundTotalVal *= monthlyFactor;
    }
    const compoundProfitVal = compoundTotalVal - contributed;

    return {
      simpleProfit: simpleProfitVal,
      simpleTotal: simpleTotalVal,
      compoundTotal: compoundTotalVal,
      compoundProfit: compoundProfitVal,
    };
  }, [initialAmount, monthlyAmount, months, periodReturn]);

  const formatCurrency = (val: number) =>
    new Intl.NumberFormat('ru-RU', {
      style: 'currency',
      currency: 'RUB',
      maximumFractionDigits: 0,
    }).format(val);

  const totalHistDisplay = totalReturnPct.toFixed(2);

  return (
    <section id="calculator" className="py-24 bg-white overflow-hidden">
      <div className="max-w-[1400px] mx-auto px-4">
        <div className="text-center mb-16">
          <h2 className="text-4xl md:text-5xl font-black mb-4">Калькулятор доходности</h2>
          <p className="text-[var(--color-text-muted)] text-lg max-w-lg mx-auto">
            Копирование сигналов AXION ({FIXED_BAR}). История бота:{' '}
            <span className="font-bold text-[var(--color-brand-green)]">
              {totalReturnPct >= 0 ? '+' : ''}
              {totalHistDisplay}%
            </span>
            .
          </p>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-16 items-start">
          <div className="lg:col-span-7 bg-[#F8F9FA] rounded-[3rem] p-8 md:p-12 border border-[var(--color-border)] shadow-sm">
            <div className="space-y-10">
              <div>
                <div className="flex justify-between items-end mb-4">
                  <label className="font-black text-xl text-[var(--color-text-dark)]">
                    Первоначальная сумма
                  </label>
                  <span className="text-2xl font-bold text-[var(--color-brand-blue)]">
                    {formatCurrency(initialAmount)}
                  </span>
                </div>
                <input
                  type="range"
                  min="10000"
                  max="1000000"
                  step="10000"
                  value={initialAmount}
                  onChange={(e) => setInitialAmount(Number(e.target.value))}
                  className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-[var(--color-brand-blue)]"
                />
                <div className="flex justify-between text-sm text-[var(--color-text-muted)] mt-2 font-medium">
                  <span>10 000 ₽</span>
                  <span>1 000 000 ₽</span>
                </div>
              </div>

              <div>
                <div className="flex justify-between items-end mb-4">
                  <label className="font-black text-xl text-[var(--color-text-dark)]">
                    Ежемесячное пополнение
                  </label>
                  <span className="text-2xl font-bold text-[var(--color-brand-green)]">
                    {formatCurrency(monthlyAmount)}
                  </span>
                </div>
                <input
                  type="range"
                  min="0"
                  max="1000000"
                  step="5000"
                  value={monthlyAmount}
                  onChange={(e) => setMonthlyAmount(Number(e.target.value))}
                  className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-[var(--color-brand-green)]"
                />
                <div className="flex justify-between text-sm text-[var(--color-text-muted)] mt-2 font-medium">
                  <span>0 ₽</span>
                  <span>1 000 000 ₽</span>
                </div>
              </div>

              <div>
                <div className="flex justify-between items-end mb-4">
                  <label className="font-black text-xl text-[var(--color-text-dark)]">
                    Срок инвестиций
                  </label>
                  <span className="text-2xl font-bold">{months} мес.</span>
                </div>
                <input
                  type="range"
                  min="1"
                  max="60"
                  step="1"
                  value={months}
                  onChange={(e) => setMonths(Number(e.target.value))}
                  className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer accent-gray-800"
                />
                <div className="flex justify-between text-sm text-[var(--color-text-muted)] mt-2 font-medium">
                  <span>1 мес.</span>
                  <span>5 лет</span>
                </div>
              </div>
            </div>
          </div>

          <div className="lg:col-span-5 flex flex-col gap-6">
            <div className="bg-white rounded-[3rem] p-8 md:p-10 border-2 border-[var(--color-brand-blue)] shadow-xl shadow-blue-500/10 relative overflow-hidden">
              <div className="absolute top-0 right-0 w-32 h-32 bg-blue-100 rounded-full blur-3xl -mr-10 -mt-10" />
              <h3 className="text-lg font-bold text-[var(--color-text-muted)] mb-2 relative z-10">
                С реинвестированием (сложный %)
              </h3>
              <div className="text-5xl md:text-6xl font-black text-[var(--color-brand-blue)] mb-4 tracking-tight relative z-10">
                {formatCurrency(compoundTotal)}
              </div>
              <div className="flex items-center gap-2 text-sm font-bold text-[var(--color-brand-green)] relative z-10 bg-green-50 w-max px-3 py-1.5 rounded-lg">
                + {formatCurrency(compoundProfit)} чистой прибыли
              </div>
            </div>

            <div className="bg-[#F8F9FA] rounded-[3rem] p-8 md:p-10 border border-[var(--color-border)] shadow-sm">
              <h3 className="text-lg font-bold text-[var(--color-text-muted)] mb-2">
                При ежемесячном снятии (без реинвеста)
              </h3>
              <div className="text-4xl md:text-5xl font-black text-[var(--color-text-dark)] mb-4 tracking-tight">
                {formatCurrency(simpleTotal)}
              </div>
              <div className="text-sm font-bold text-[var(--color-text-muted)]">
                + {formatCurrency(simpleProfit)} чистой прибыли
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
