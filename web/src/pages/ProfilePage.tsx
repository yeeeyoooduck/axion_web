import { useSelector } from 'react-redux';
import type { RootState } from '../store';

export function ProfilePage() {
  const { id, email } = useSelector((state: RootState) => state.user);
  const { balanceUSDT, positions, closedTrades, autoTradingEnabled } = useSelector(
    (state: RootState) => state.demoAccount,
  );

  const initial = (email?.trim()?.[0] ?? 'U').toUpperCase();

  return (
    <div className="max-w-3xl mx-auto w-full space-y-6">
      <div className="bg-white rounded-3xl border border-[var(--color-border)] shadow-sm p-6 md:p-8">
        <h2 className="text-2xl font-black mb-5">Личный кабинет</h2>
        <div className="flex items-center gap-4 mb-6">
          <div className="w-14 h-14 rounded-full bg-blue-100 text-[var(--color-brand-blue)] flex items-center justify-center text-xl font-black">
            {initial}
          </div>
          <div>
            <div className="text-sm text-[var(--color-text-muted)]">Email</div>
            <div className="text-lg font-bold">{email || '—'}</div>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div className="rounded-2xl border border-[var(--color-border)] bg-[#F8F9FA] p-4">
            <div className="text-xs text-[var(--color-text-muted)] mb-1">ID пользователя</div>
            <div className="text-lg font-bold">{id ?? '—'}</div>
          </div>
          <div className="rounded-2xl border border-[var(--color-border)] bg-[#F8F9FA] p-4">
            <div className="text-xs text-[var(--color-text-muted)] mb-1">Демо-баланс (USDT)</div>
            <div className="text-lg font-bold tabular-nums">
              ${balanceUSDT.toLocaleString(undefined, { maximumFractionDigits: 2 })}
            </div>
          </div>
          <div className="rounded-2xl border border-[var(--color-border)] bg-[#F8F9FA] p-4">
            <div className="text-xs text-[var(--color-text-muted)] mb-1">Открытые сделки</div>
            <div className="text-lg font-bold">{positions.length}</div>
          </div>
          <div className="rounded-2xl border border-[var(--color-border)] bg-[#F8F9FA] p-4">
            <div className="text-xs text-[var(--color-text-muted)] mb-1">Закрытые сделки</div>
            <div className="text-lg font-bold">{closedTrades.length}</div>
          </div>
        </div>

        <div className="mt-4 rounded-2xl border border-[var(--color-border)] bg-[#F8F9FA] p-4">
          <div className="text-xs text-[var(--color-text-muted)] mb-1">Автоторговля</div>
          <div className="text-sm font-bold">
            {autoTradingEnabled ? 'Включена' : 'Выключена'}
          </div>
        </div>
      </div>
    </div>
  );
}
