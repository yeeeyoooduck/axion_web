import { Link } from 'react-router-dom'
import { ArrowUpRight } from 'lucide-react'
import { AI_NEWS_IMPACT_STYLES } from '../data/aiNews'
import { NewsImpactScore } from './NewsImpactScore'
import { useAiNewsFeed } from '../hooks/useAiNewsFeed'

export function AiNewsFeed() {
  const { items, loading, error } = useAiNewsFeed(4)

  return (
    <div className="min-h-[200px] h-auto lg:h-full lg:min-h-0 flex flex-col bg-white p-3 rounded-2xl border border-[var(--color-border)] shadow-sm">
      <div className="flex items-center gap-2 mb-2.5 shrink-0">
        <span className="w-2 h-2 rounded-full bg-[var(--color-brand-blue)] animate-pulse shadow-[0_0_6px_rgba(26,115,232,0.5)]" />
        <h3 className="font-bold text-sm flex-1">Лента ИИ</h3>
        <Link
          to="/dashboard/news"
          className="inline-flex items-center justify-center w-7 h-7 rounded-lg text-[var(--color-brand-blue)] bg-[#EEF2FF] hover:bg-[#EEF2FF]/80 transition-colors"
          title="Вся лента новостей"
          aria-label="Открыть полную ленту ИИ"
        >
          <ArrowUpRight size={14} strokeWidth={2.5} />
        </Link>
      </div>

      <div className="flex-1 min-h-0 relative pl-3 ml-0.5 border-l-2 border-[var(--color-brand-blue)]/20">
        {loading && items.length === 0 ? (
          <p className="text-xs text-[var(--color-text-muted)] pl-3">Загрузка…</p>
        ) : null}
        {!loading && error ? (
          <p className="text-xs text-red-600 pl-3">{error}</p>
        ) : null}
        {!loading && !error && items.length === 0 ? (
          <p className="text-xs text-[var(--color-text-muted)] pl-3">
            Новостей пока нет. Запустите worker/beat и дождитесь синхронизации.
          </p>
        ) : null}
        <div className="space-y-2.5 overflow-y-auto h-full pr-1">
          {items.map((news) => {
            const style = AI_NEWS_IMPACT_STYLES[news.impact]
            return (
              <Link
                key={news.id}
                to="/dashboard/news"
                className="block pl-3 py-0.5 relative rounded-r-lg hover:bg-[#F0F4F8]/80 transition-colors"
              >
                <div
                  className={`absolute -left-[17px] top-2 w-2 h-2 rounded-full ring-2 ring-white ${style.dot}`}
                />
                <div className="text-[10px] text-[var(--color-text-muted)]">{news.time}</div>
                <div className="text-xs font-medium leading-snug text-[var(--color-text-dark)]">
                  {news.title}
                </div>
                <div className="mt-0.5">
                  <NewsImpactScore score={news.score} className={style.text} />
                </div>
              </Link>
            )
          })}
        </div>
      </div>
    </div>
  )
}
