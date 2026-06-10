import { Sparkles } from 'lucide-react'

import { NewsArticleBody } from '../components/NewsArticleBody'

import { NewsImpactScore } from '../components/NewsImpactScore'

import { AI_NEWS_IMPACT_STYLES } from '../data/aiNews'

import { useAiNewsFeed } from '../hooks/useAiNewsFeed'



export function AiNewsFeedPage() {

  const { items, loading, error } = useAiNewsFeed(50)



  return (

    <div className="max-w-2xl mx-auto w-full pb-8">

      {loading && items.length === 0 ? (

        <p className="text-sm text-[var(--color-text-muted)] mb-6">Загрузка новостей…</p>

      ) : null}



      {!loading && error ? (

        <div className="mb-6 rounded-xl border border-red-200 bg-red-50 text-red-700 text-sm px-4 py-3">

          {error}

        </div>

      ) : null}



      {!loading && !error && items.length === 0 ? (

        <div className="rounded-2xl border border-dashed border-[var(--color-border)] bg-[#F8F9FA] p-10 text-center">

          <p className="font-medium text-[var(--color-text-dark)] mb-1">Новостей пока нет</p>

          <p className="text-sm text-[var(--color-text-muted)]">

            Убедитесь, что запущены worker и beat — синк RSS/CryptoPanic идёт по расписанию.

          </p>

        </div>

      ) : null}



      <div className="space-y-4">

        {items.map((news) => {

          const style = AI_NEWS_IMPACT_STYLES[news.impact]

          return (

            <article

              key={news.id}

              className="bg-white rounded-2xl border border-[var(--color-border)] shadow-sm overflow-hidden hover:shadow-md transition-shadow"

            >

              <div className="p-4 pb-3 flex gap-3">

                <div className="shrink-0 w-10 h-10 rounded-full bg-[#EEF2FF] flex items-center justify-center text-[var(--color-brand-blue)]">

                  <Sparkles size={18} />

                </div>

                <div className="min-w-0 flex-1">

                  <div className="flex flex-wrap items-center gap-x-2 gap-y-0.5">

                    <span className="font-bold text-sm text-[var(--color-text-dark)]">

                      {news.source}

                    </span>

                    <span className="text-[var(--color-text-muted)] text-xs">·</span>

                    <time className="text-xs text-[var(--color-text-muted)]">{news.time}</time>

                  </div>

                  <h2 className="font-bold text-base mt-1.5 leading-snug text-[var(--color-text-dark)]">

                    {news.url ? (

                      <a

                        href={news.url}

                        target="_blank"

                        rel="noopener noreferrer"

                        className="hover:text-[var(--color-brand-blue)]"

                      >

                        {news.title}

                      </a>

                    ) : (

                      news.title

                    )}

                  </h2>

                </div>

              </div>



              <div className="px-4 pb-4 pl-[3.75rem]">

                <NewsArticleBody summary={news.summary} url={news.url} />



                <div className="flex flex-wrap items-center gap-2 mt-3">

                  <span

                    className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md border text-xs font-bold ${style.badge}`}

                  >

                    <span className={`w-1.5 h-1.5 rounded-full ${style.dot}`} />

                    {style.label}

                  </span>

                  <NewsImpactScore score={news.score} className={style.text} />

                  {news.tags.map((tag) => (

                    <span

                      key={tag}

                      className="text-[10px] px-2 py-0.5 rounded-full bg-[#F0F4F8] text-[var(--color-text-muted)]"

                    >

                      #{tag}

                    </span>

                  ))}

                </div>

              </div>

            </article>

          )

        })}

      </div>



      {items.length > 0 ? (

        <p className="text-center text-xs text-[var(--color-text-muted)] mt-8">

          Показано {items.length} материалов

        </p>

      ) : null}

    </div>

  )

}

