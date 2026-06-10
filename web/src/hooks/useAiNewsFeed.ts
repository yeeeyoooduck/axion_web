import { useCallback, useEffect, useState } from 'react'
import { fetchNewsFeed, type AiNewsItem } from '../api'
import { stripHtml } from '../utils/plainText'

export function useAiNewsFeed(limit = 30) {
  const [items, setItems] = useState<AiNewsItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const reload = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await fetchNewsFeed(limit)
      setItems(
        data.map((item) => ({
          ...item,
          title: stripHtml(item.title),
          summary: stripHtml(item.summary),
        })),
      )
    } catch (e) {
      setItems([])
      setError(e instanceof Error ? e.message : 'Не удалось загрузить новости')
    } finally {
      setLoading(false)
    }
  }, [limit])

  useEffect(() => {
    void reload()
    const id = window.setInterval(() => void reload(), 60_000)
    return () => window.clearInterval(id)
  }, [reload])

  return { items, loading, error, reload }
}
