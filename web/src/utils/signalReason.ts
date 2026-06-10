import type { SignalResponse } from '../api'

export function parseReasonBullets(reason: string): string[] {
  if (!reason.trim()) return []
  return reason
    .split(/\s*\|\s*/)
    .map((s) => s.trim())
    .filter(Boolean)
}

export type SignalTone = 'long' | 'short' | 'flat'

export function signalSideMeta(side: string | undefined | null): {
  label: string
  action: string
  tone: SignalTone
} {
  const s = (side ?? '').toUpperCase()
  if (s === 'LONG') {
    return { label: 'LONG', action: 'Лонг', tone: 'long' }
  }
  if (s === 'SHORT') {
    return { label: 'SHORT', action: 'Шорт', tone: 'short' }
  }
  return { label: 'NO_SIGNAL', action: 'Без входа', tone: 'flat' }
}

export function modelLabel(modelName: string | undefined): string {
  if (!modelName) return 'LSTM'
  if (modelName === 'hybrid') return 'Новости + EMA/RSI + LSTM'
  return modelName
}

export type IndicatorRow = { name: string; value: string; raw: number | null }

export type MlSummary = {
  predicted: number
  direction: string
  directionLabel: string
  directionTone: 'up' | 'down' | 'flat'
  confidence: number
}

export type ParsedSignalDetails = {
  logic: string[]
  indicators: IndicatorRow[]
  ml: MlSummary | null
}

function fmtPrice(n: number): string {
  return n.toLocaleString(undefined, { maximumFractionDigits: 2 })
}

function fmtNum(n: number, digits = 2): string {
  return n.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
}

export function mlDirectionMeta(dir: string): {
  label: string
  tone: 'up' | 'down' | 'flat'
} {
  const d = dir.toUpperCase()
  if (d === 'UP') return { label: 'Рост', tone: 'up' }
  if (d === 'DOWN') return { label: 'Падение', tone: 'down' }
  return { label: 'Боковик', tone: 'flat' }
}

function parseIndicatorSegment(segment: string): IndicatorRow[] | null {
  if (!/EMA\d+=|RSI\d+=/i.test(segment)) return null
  const rows: IndicatorRow[] = []
  for (const m of segment.matchAll(/EMA(\d+)=([\d.]+)/gi)) {
    const raw = parseFloat(m[2])
    rows.push({
      name: `EMA ${m[1]}`,
      value: fmtNum(raw, 2),
      raw: Number.isFinite(raw) ? raw : null,
    })
  }
  for (const m of segment.matchAll(/RSI(\d+)=([\d.]+)/gi)) {
    const raw = parseFloat(m[2])
    rows.push({
      name: `RSI ${m[1]}`,
      value: fmtNum(raw, 1),
      raw: Number.isFinite(raw) ? raw : null,
    })
  }
  return rows.length ? rows : null
}

function parseMlSegment(segment: string): MlSummary | null {
  const m = segment.match(
    /ML_pred=([\d.]+).*?ML_dir=(\w+).*?conf=([\d.]+)/i,
  )
  if (!m) return null
  const predicted = parseFloat(m[1])
  const confidence = parseFloat(m[3])
  const direction = m[2].toUpperCase()
  const { label, tone } = mlDirectionMeta(direction)
  if (!Number.isFinite(predicted) || !Number.isFinite(confidence)) return null
  return {
    predicted,
    direction,
    directionLabel: label,
    directionTone: tone,
    confidence,
  }
}

const ML_DIR_RU: Record<string, string> = {
  UP: 'рост цены',
  DOWN: 'снижение цены',
  FLAT: 'боковое движение без явного направления',
}

function humanizeNewsSegment(segment: string): string | null {
  const m = segment.match(
    /News_bias=(\w+)\s+News_score=([+-]?[\d.]+)\s+n=(\d+)/i,
  )
  if (!m) return null
  const bias = m[1].toUpperCase()
  const score = parseFloat(m[2])
  const n = parseInt(m[3], 10)
  if (bias === 'NEUTRAL' || (Number.isFinite(score) && Math.abs(score) < 0.12)) {
    if (n <= 1) {
      return (
        'Новости по BTC сейчас нейтральные: свежие заголовки почти не давят на цену ' +
        'ни вверх, ни вниз. Решение в основном по графику.'
      )
    }
    return (
      `За последние часы в ленте ${n} материалов — общий тон спокойный, без явного перевеса покупателей или продавцов.`
    )
  }
  if (bias === 'BULLISH') {
    return (
      `Новости скорее позитивные (${n} материалов): заголовки могут поддерживать покупателей, ` +
      'если график не показывает обратное.'
    )
  }
  if (bias === 'BEARISH') {
    return (
      `Новости скорее негативные (${n} материалов): продавцы могут чувствовать себя увереннее — ` +
      'ленте есть вес в сторону давления вниз.'
    )
  }
  return 'Новости учтены, но явного настроения в ленте нет.'
}

function isTechnicalOnlySegment(segment: string): boolean {
  const t = segment.trim()
  if (!t) return true
  if (/^EMA\d+=/i.test(t) && /RSI\d+=/i.test(t)) return true
  if (/^ML_pred=/i.test(t)) return true
  if (/^News_bias=/i.test(t)) return true
  if (/^quality=[\d.]+$/i.test(t)) return true
  return false
}

export function logicBulletsForDisplay(reason: string): string[] {
  const out: string[] = []
  for (const segment of parseReasonBullets(reason)) {
    if (isTechnicalOnlySegment(segment)) {
      const news = humanizeNewsSegment(segment)
      if (news) out.push(news)
      continue
    }
    const newsInline = segment.match(/^\s*Новости:/)
    if (newsInline) {
      out.push(segment.trim())
      continue
    }
    const line = humanizeLogicLine(segment)
    if (line.trim()) out.push(line)
  }
  return out
}

export function displayReasonSummary(reason: string): string {
  const bullets = logicBulletsForDisplay(reason)
  if (bullets.length > 0) return bullets.join(' ')
  return humanizeLogicLine(reason)
}

export function humanizeLogicLine(line: string): string {
  const t = line.trim()
  if (!t) return line

  const newsLegacy = humanizeNewsSegment(t)
  if (newsLegacy) return newsLegacy

  if (/^Новости:/i.test(t)) return t

  const gap = t.match(
    /Зазор EMA \(([\d.]+)% цены\) меньше минимума ([\d.]+)% — вход отменён/i,
  )
  if (gap) {
    const [, actual, min] = gap
    return (
      `На графике быстрая и медленная скользящие средние почти слились — разница между ними всего около ${actual}% от цены, ` +
      `а для уверенного входа нужно не меньше ${min}%. Сейчас тренд слабый и рынок может резко развернуться. ` +
      `Советуем не входить в сделку и дождаться более явного движения; иначе высок риск попасть в ложный пробой.`
    )
  }

  const emaLong = t.match(/EMA(\d+) выше EMA(\d+) и RSI>=([\d.]+)/i)
  if (emaLong) {
    const [, fast, slow, rsi] = emaLong
    return (
      `На графике сейчас больше силы у покупателей. Цена развивает рост: «быстрая» линия тренда (средняя за ~${fast} свечей) ` +
      `идёт выше «медленной» (за ~${slow} свечей) — это восходящий тренд. Индикатор RSI (насколько рынок «перегрет» покупками) ` +
      `не ниже ${rsi}, то есть импульс вверх не выдохся. В такой обстановке бот рассматривает лонг — ставку на продолжение роста.`
    )
  }

  const emaShort = t.match(/EMA(\d+) ниже EMA(\d+) и RSI<=([\d.]+)/i)
  if (emaShort) {
    const [, fast, slow, rsi] = emaShort
    return (
      `На графике продавцы заметно активнее: цена под давлением вниз. Быстрая средняя (около ${fast} свечей) ниже медленной (~${slow}) — ` +
      `это нисходящий тренд. RSI не выше ${rsi}: покупатели не перехватывают инициативу, рынок не «перекуплен» снизу. ` +
      `По правилам бота это подходящая картина для шорта — ожидание дальнейшего снижения, пока тренд и новости не спорят.`
    )
  }

  if (/^Условия LONG\/SHORT не выполнены$/i.test(t)) {
    return (
      'На графике нет одновременного сочетания тренда и импульса, которое мы требуем для входа: средние либо не согласованы по направлению, ' +
      'либо RSI не подтверждает движение. Сейчас лучше остаться вне сделки и дождаться более ясной картины.'
    )
  }

  if (/^Недостаточно данных для расчёта индикаторов$/i.test(t)) {
    return (
      'Пока недостаточно свечей, чтобы посчитать индикаторы. Обновите данные или подождите — без них мы не можем дать обоснованный сигнал.'
    )
  }

  const htfHist = t.match(/Фильтр старшего ТФ \(([^)]+)\): недостаточно истории для EMA/i)
  if (htfHist) {
    return (
      `Для проверки общего тренда на таймфрейме ${htfHist[1]} не хватает истории. ` +
      'Вход временно не рекомендуем, пока не накопится достаточно данных.'
    )
  }

  const htfCalc = t.match(/Фильтр старшего ТФ \(([^)]+)\): не удалось посчитать EMA/i)
  if (htfCalc) {
    return (
      `Не удалось оценить тренд на старшем таймфрейме ${htfCalc[1]}. Без этой проверки вход не открываем — дождитесь следующего обновления.`
    )
  }

  const htfLong = t.match(/LONG отменён: на (\S+) EMA\d+≤EMA\d+ \(нет бычьего тренда\)/i)
  if (htfLong) {
    return (
      `На старшем таймфрейме ${htfLong[1]} нет устойчивого роста — быстрая средняя не выше медленной. ` +
      'Даже если на часовом графике мелькает лонг, общий тренд его не поддерживает. Вход отменён, чтобы не идти против старшего движения.'
    )
  }

  const htfShort = t.match(/SHORT отменён: на (\S+) EMA\d+≥EMA\d+ \(нет медвежьего тренда\)/i)
  if (htfShort) {
    return (
      `На старшем таймфрейме ${htfShort[1]} нет выраженного снижения — быстрая средняя не ниже медленной. ` +
      'Шорт по часовому сигналу без поддержки старшего тренда слишком рискован, поэтому вход не рекомендуем.'
    )
  }

  const mlLong = t.match(/Фильтр EMA\/RSI за LONG, но ML=(\w+) \(отмена\)/i)
  if (mlLong) {
    const dir = ML_DIR_RU[mlLong[1].toUpperCase()] ?? mlLong[1]
    return (
      'По классическим индикаторам картина за лонг, но нейросеть на следующий бар ожидает ' +
      `${dir}. Мы не открываем сделку, пока прогноз LSTM не совпадает с направлением — иначе высок риск войти против модели.`
    )
  }

  const mlShort = t.match(/Фильтр EMA\/RSI за SHORT, но ML=(\w+) \(отмена\)/i)
  if (mlShort) {
    const dir = ML_DIR_RU[mlShort[1].toUpperCase()] ?? mlShort[1]
    return (
      'Индикаторы склоняются к шорту, но LSTM видит ' +
      `${dir} и не подтверждает продажу. Вход отложен до согласия правил и модели.`
    )
  }

  if (/LONG по сентименту новостей/i.test(t)) {
    return (
      'EMA/RSI вход не дают, но агрегированный сентимент новостей достаточно бычий — ' +
      'сигнал сформирован по ленте ИИ (новости важнее теханализа).'
    )
  }

  if (/SHORT по сентименту новостей/i.test(t)) {
    return (
      'Теханализ нейтрален, а новости дают устойчивый негативный уклон — ' +
      'открываем шорт по приоритету ленты ИИ.'
    )
  }

  if (/Подтверждено новостями/i.test(t)) {
    return (
      'График и лента новостей смотрят в одну сторону — заголовки не противоречат сигналу, ' +
      'а скорее подтверждают его. Для нас это более спокойный вход, чем когда новости спорят с графиком.'
    )
  }

  if (/LONG отменён: медвежий сентимент новостей/i.test(t)) {
    return (
      'Лонг по графику отменён: свежие новости по BTC скорее негативные. ' +
      'Когда заголовки давят вниз, мы не открываем покупку только по индикаторам — приоритет у ленты.'
    )
  }

  if (/SHORT отменён: бычий сентимент новостей/i.test(t)) {
    return (
      'Шорт по графику отменён: новости скорее позитивные — покупатели могут получить поддержку от ленты. ' +
      'Продажу против такого фона бот не рекомендует.'
    )
  }

  const qualityCancel = t.match(
    /Вход (\w+) отменён: качество ([\d.]+)\s*<\s*порога/i,
  )
  if (qualityCancel) {
    return (
      'Вход отменён: график, новости и прогноз нейросети недостаточно согласны между собой. ' +
      'Так отсекаются «сомнительные» сигналы — когда один фактор за, а другие против.'
    )
  }

  if (/quality=[\d.]+/i.test(t) && t.length < 40) {
    return (
      'Сигнал прошёл проверку согласованности: несколько факторов (график, новости, модель) смотрят в одну сторону.'
    )
  }

  if (/Фильтр: LSTM=(\w+) против LONG/i.test(t)) {
    return (
      'Лонг отменён: ценовая LSTM ожидает снижение на следующий бар. Вход возможен при согласии с сильными новостями.'
    )
  }

  if (/Фильтр: LSTM=(\w+) против SHORT/i.test(t)) {
    return (
      'Шорт отменён: LSTM ожидает рост. При бычьей ленте новостей такой вход не открываем.'
    )
  }

  if (/качество [\d.]+ < порога/i.test(t)) {
    return (
      'Сигнал отменён фильтром качества: новости, индикаторы и LSTM недостаточно согласованы. ' +
      'Так отсекаются слабые входы, которые тянут PnL в минус в истории.'
    )
  }

  return line
}

export function parseSignalDetails(reason: string): ParsedSignalDetails {
  const logic: string[] = []
  let indicators: IndicatorRow[] = []
  let ml: MlSummary | null = null

  for (const segment of parseReasonBullets(reason)) {
    const ind = parseIndicatorSegment(segment)
    if (ind) {
      indicators = ind
      continue
    }
    const mlPart = parseMlSegment(segment)
    if (mlPart) {
      ml = mlPart
      continue
    }
    if (isTechnicalOnlySegment(segment)) {
      const news = humanizeNewsSegment(segment)
      if (news) logic.push(news)
      continue
    }
    if (/^quality=[\d.]+$/i.test(segment.trim())) continue
    logic.push(segment)
  }

  return { logic, indicators, ml }
}

export function indicatorsFromSignal(
  signal: SignalResponse,
  settings?: { emaFast?: number; emaSlow?: number; rsiPeriod?: number },
): IndicatorRow[] {
  const rows: IndicatorRow[] = []
  const ef = settings?.emaFast ?? 20
  const es = settings?.emaSlow ?? 50
  const rp = settings?.rsiPeriod ?? 14
  if (signal.ema_fast != null) {
    rows.push({
      name: `EMA ${ef}`,
      value: fmtNum(signal.ema_fast, 2),
      raw: signal.ema_fast,
    })
  }
  if (signal.ema_slow != null) {
    rows.push({
      name: `EMA ${es}`,
      value: fmtNum(signal.ema_slow, 2),
      raw: signal.ema_slow,
    })
  }
  if (signal.rsi != null) {
    rows.push({
      name: `RSI ${rp}`,
      value: fmtNum(signal.rsi, 1),
      raw: signal.rsi,
    })
  }
  return rows
}

export function buildMlSummary(
  predicted: number | null | undefined,
  confidence: number | null | undefined,
  parsed: MlSummary | null,
): MlSummary | null {
  const pred = predicted ?? parsed?.predicted
  const conf = confidence ?? parsed?.confidence
  if (pred == null || conf == null) return parsed
  const dir = parsed?.direction ?? 'FLAT'
  const { label, tone } = mlDirectionMeta(dir)
  return {
    predicted: pred,
    direction: dir,
    directionLabel: label,
    directionTone: tone,
    confidence: conf,
  }
}

export { fmtPrice }
