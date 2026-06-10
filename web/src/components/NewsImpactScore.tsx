export function NewsImpactScore({ score, className = '' }: { score: string; className?: string }) {
  const tip =
    'Ориентир модели: насколько тон новости может сдвинуть BTC за ~1 час (обычно ±0.3–1%). ' +
    'Это не PnL бота, не размер позиции и не гарантия движения.'

  return (
    <span
      className={`inline-flex flex-col gap-0.5 ${className}`}
      title={tip}
    >
      <span className="text-[10px] font-medium text-[var(--color-text-muted)] normal-case tracking-normal">
        Ожидаемый сдвиг BTC (~1 ч)
      </span>
      <span className="text-xs font-bold tabular-nums leading-none">{score}</span>
    </span>
  )
}
