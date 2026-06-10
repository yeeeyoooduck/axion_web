export function stripHtml(text: string): string {
  if (!text) return ''
  const decoded = text
    .replace(/&nbsp;/gi, ' ')
    .replace(/&amp;/gi, '&')
    .replace(/&lt;/gi, '<')
    .replace(/&gt;/gi, '>')
    .replace(/&quot;/gi, '"')
    .replace(/&#39;/gi, "'")
  return decoded
    .replace(/<script[\s\S]*?<\/script>/gi, ' ')
    .replace(/<style[\s\S]*?<\/style>/gi, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

export const NEWS_SUMMARY_PREVIEW_LEN = 240

export function truncatePlain(text: string, maxLen = NEWS_SUMMARY_PREVIEW_LEN): string {
  const t = text.trim()
  if (t.length <= maxLen) return t
  const cut = t.slice(0, maxLen).replace(/\s+\S*$/, '')
  return `${cut}…`
}
