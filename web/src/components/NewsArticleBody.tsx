import { useState } from 'react'
import { ExternalLink } from 'lucide-react'
import {
  NEWS_SUMMARY_PREVIEW_LEN,
  stripHtml,
  truncatePlain,
} from '../utils/plainText'

type Props = {
  summary: string
  url?: string | null
  previewLen?: number
}

export function NewsArticleBody({ summary, url, previewLen = NEWS_SUMMARY_PREVIEW_LEN }: Props) {
  const [expanded, setExpanded] = useState(false)
  const plain = stripHtml(summary)
  const needsMore = plain.length > previewLen
  const preview = truncatePlain(plain, previewLen)
  const shown = expanded || !needsMore ? plain : preview

  return (
    <div>
      <p className="text-sm text-[var(--color-text-muted)] leading-relaxed">{shown}</p>
      {needsMore ? (
        <div className="mt-2">
          {url ? (
            <a
              href={url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--color-brand-blue)] hover:underline"
            >
              Читать полностью
              <ExternalLink size={12} aria-hidden />
            </a>
          ) : (
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              className="text-xs font-semibold text-[var(--color-brand-blue)] hover:underline"
            >
              {expanded ? 'Свернуть' : 'Читать полностью'}
            </button>
          )}
        </div>
      ) : url ? (
        <div className="mt-2">
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--color-brand-blue)] hover:underline"
          >
            Открыть источник
            <ExternalLink size={12} aria-hidden />
          </a>
        </div>
      ) : null}
    </div>
  )
}
