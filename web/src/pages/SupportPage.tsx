import { useMemo, useState } from 'react';
import { useSelector } from 'react-redux';
import type { RootState } from '../store';

type SupportMessage = {
  id: string;
  role: 'user' | 'support';
  text: string;
  createdAt: string;
};

type SupportThread = {
  id: string;
  title: string;
  status: 'open' | 'waiting' | 'closed';
  updatedAt: string;
  messages: SupportMessage[];
};

const STATUS_LABEL: Record<SupportThread['status'], string> = {
  open: 'Открыт',
  waiting: 'Ожидает ответа',
  closed: 'Закрыт',
};

const STATUS_STYLE: Record<SupportThread['status'], string> = {
  open: 'bg-green-100 text-green-700',
  waiting: 'bg-amber-100 text-amber-700',
  closed: 'bg-gray-100 text-gray-600',
};

function nowIso(): string {
  return new Date().toISOString();
}

function formatTime(iso: string): string {
  return new Date(iso).toLocaleString();
}

function defaultThreads(): SupportThread[] {
  return [
    {
      id: 'thread-1',
      title: 'Вопрос по автоторговле',
      status: 'waiting',
      updatedAt: nowIso(),
      messages: [
        {
          id: 'm1',
          role: 'user',
          text: 'Добрый день! Не понимаю, почему сигнал NO_SIGNAL закрыл позицию.',
          createdAt: nowIso(),
        },
        {
          id: 'm2',
          role: 'support',
          text: 'Здравствуйте! При NO_SIGNAL демо-позиция может закрываться по правилам автоторговли. Подробности — в разделе «Торговля» и в описании сигнала.',
          createdAt: nowIso(),
        },
      ],
    },
  ];
}

export function SupportPage() {
  const userId = useSelector((state: RootState) => state.user.id);
  const storageKey = useMemo(() => `axion_support_threads_${userId ?? 'anon'}`, [userId]);
  const [threads, setThreads] = useState<SupportThread[]>(() => {
    const raw = localStorage.getItem(storageKey);
    if (!raw) return defaultThreads();
    try {
      const parsed = JSON.parse(raw) as SupportThread[];
      return parsed.length > 0 ? parsed : defaultThreads();
    } catch {
      return defaultThreads();
    }
  });
  const [activeId, setActiveId] = useState<string>(threads[0]?.id ?? '');
  const [draft, setDraft] = useState('');

  const persist = (next: SupportThread[]) => {
    setThreads(next);
    localStorage.setItem(storageKey, JSON.stringify(next));
  };

  const activeThread = threads.find((t) => t.id === activeId) ?? threads[0] ?? null;

  const createThread = () => {
    const id = `thread-${Date.now()}`;
    const thread: SupportThread = {
      id,
      title: 'Новый чат с поддержкой',
      status: 'open',
      updatedAt: nowIso(),
      messages: [
        {
          id: `m-${Date.now()}`,
          role: 'support',
          text: 'Здравствуйте! Опишите ваш вопрос, и поддержка ответит в этом чате.',
          createdAt: nowIso(),
        },
      ],
    };
    const next = [thread, ...threads];
    persist(next);
    setActiveId(id);
  };

  const sendMessage = () => {
    if (!activeThread) return;
    const text = draft.trim();
    if (!text) return;
    const msg: SupportMessage = {
      id: `m-${Date.now()}`,
      role: 'user',
      text,
      createdAt: nowIso(),
    };
    const next: SupportThread[] = threads.map((t) =>
      t.id === activeThread.id
        ? {
            ...t,
            status: 'open' as const,
            updatedAt: msg.createdAt,
            title: t.title === 'Новый чат с поддержкой' ? text.slice(0, 40) : t.title,
            messages: [...t.messages, msg],
          }
        : t,
    );
    persist(next);
    setDraft('');
  };

  return (
    <div className="bg-white rounded-3xl border border-[var(--color-border)] shadow-sm h-full min-h-0 flex flex-col lg:grid lg:grid-cols-[320px_1fr] overflow-hidden">
      <aside className="border-r border-[var(--color-border)] p-4 bg-[#F8F9FA] shrink-0 lg:shrink lg:flex lg:flex-col lg:min-h-0">
        <button
          type="button"
          onClick={createThread}
          className="w-full mb-4 px-4 py-2.5 rounded-xl bg-[var(--color-brand-blue)] text-white font-bold text-sm hover:opacity-90"
        >
          + Новый чат
        </button>
        <div className="space-y-2 lg:flex-1 lg:min-h-0 lg:overflow-y-auto pr-1 max-h-[40vh] lg:max-h-none">
          {threads.map((thread) => (
            <button
              key={thread.id}
              type="button"
              onClick={() => setActiveId(thread.id)}
              className={`w-full text-left p-3 rounded-xl border transition-colors ${
                thread.id === activeId
                  ? 'bg-white border-[var(--color-brand-blue)]'
                  : 'bg-white/60 border-[var(--color-border)] hover:bg-white'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <div className="font-bold text-sm truncate">{thread.title}</div>
                <span className={`text-[10px] px-2 py-0.5 rounded-full font-medium ${STATUS_STYLE[thread.status]}`}>
                  {STATUS_LABEL[thread.status]}
                </span>
              </div>
              <div className="text-[10px] text-[var(--color-text-muted)] mt-1">
                {formatTime(thread.updatedAt)}
              </div>
            </button>
          ))}
        </div>
      </aside>

      <section className="flex flex-col flex-1 min-h-0">
        {activeThread ? (
          <>
            <div className="p-4 border-b border-[var(--color-border)] flex items-center justify-between">
              <div>
                <h2 className="text-lg font-black">{activeThread.title}</h2>
                <p className="text-xs text-[var(--color-text-muted)]">
                  Чат с поддержкой AXION
                </p>
              </div>
              <span className={`text-xs px-2.5 py-1 rounded-full font-medium ${STATUS_STYLE[activeThread.status]}`}>
                {STATUS_LABEL[activeThread.status]}
              </span>
            </div>

            <div className="flex-1 min-h-0 overflow-y-auto p-4 space-y-3 bg-[#FBFCFD]">
              {activeThread.messages.map((m) => (
                <div
                  key={m.id}
                  className={`max-w-[80%] rounded-2xl px-3 py-2 ${
                    m.role === 'user'
                      ? 'ml-auto bg-[var(--color-brand-blue)] text-white'
                      : 'mr-auto bg-white border border-[var(--color-border)] text-[var(--color-text-dark)]'
                  }`}
                >
                  <p className="text-sm leading-relaxed whitespace-pre-wrap">{m.text}</p>
                  <p
                    className={`text-[10px] mt-1 ${
                      m.role === 'user' ? 'text-blue-100' : 'text-[var(--color-text-muted)]'
                    }`}
                  >
                    {formatTime(m.createdAt)}
                  </p>
                </div>
              ))}
            </div>

            <div className="p-4 border-t border-[var(--color-border)] bg-white shrink-0">
              <div className="flex items-end gap-2">
                <textarea
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                  placeholder="Опишите ваш вопрос..."
                  className="flex-1 min-h-[44px] max-h-40 rounded-xl border border-[var(--color-border)] bg-[#F8F9FA] px-3 py-2 text-sm outline-none focus:border-[var(--color-brand-blue)] resize-y"
                />
                <button
                  type="button"
                  onClick={sendMessage}
                  className="px-4 py-2.5 rounded-xl bg-[var(--color-brand-blue)] text-white font-bold text-sm hover:opacity-90"
                >
                  Отправить
                </button>
              </div>
            </div>
          </>
        ) : (
          <div className="h-full flex items-center justify-center text-[var(--color-text-muted)]">
            Создайте первый чат с поддержкой
          </div>
        )}
      </section>
    </div>
  );
}
