import { useState } from 'react';
import { TradesHistoryTab } from '../components/history/TradesHistoryTab';
import { SignalsHistoryTab } from '../components/history/SignalsHistoryTab';

type TabId = 'trades' | 'signals';

const TABS: { id: TabId; label: string }[] = [
  { id: 'trades', label: 'История сделок' },
  { id: 'signals', label: 'История сигналов' },
];

export function HistoryPage() {
  const [tab, setTab] = useState<TabId>('signals');

  return (
    <div className="bg-white rounded-3xl border border-[var(--color-border)] shadow-sm overflow-hidden">
      <div className="flex flex-wrap gap-1 p-2 border-b border-[var(--color-border)] bg-[#F8F9FA]">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`px-4 py-2.5 rounded-xl text-sm font-bold transition-colors ${
              tab === t.id
                ? 'bg-white text-[var(--color-brand-blue)] shadow-sm'
                : 'text-[var(--color-text-muted)] hover:text-[var(--color-text-dark)]'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="p-6 md:p-8">
        {tab === 'trades' ? <TradesHistoryTab /> : <SignalsHistoryTab />}
      </div>
    </div>
  );
}
