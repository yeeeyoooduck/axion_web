export const AI_NEWS_IMPACT_STYLES = {
  positive: {
    dot: 'bg-[var(--color-brand-green)]',
    text: 'text-[var(--color-brand-green)]',
    badge: 'bg-green-50 text-green-700 border-green-100',
    label: 'Позитив',
  },
  negative: {
    dot: 'bg-red-500',
    text: 'text-red-500',
    badge: 'bg-red-50 text-red-700 border-red-100',
    label: 'Негатив',
  },
  neutral: {
    dot: 'bg-gray-400',
    text: 'text-gray-500',
    badge: 'bg-gray-50 text-gray-600 border-gray-200',
    label: 'Нейтрально',
  },
} as const
