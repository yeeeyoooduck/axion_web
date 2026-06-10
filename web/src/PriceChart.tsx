import { useEffect, useRef, useState } from 'react'
import {
  CandlestickSeries,
  createChart,
  CrosshairMode,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from 'lightweight-charts'
import type { CandleRow } from './api'

type Props = {
  candles: CandleRow[]
  positions?: Array<{
    id: number
    type: 'long' | 'short'
    openTime: number
    entryPrice: number
    stakeUSDT: number
    leverage: number
  }>
  loading?: boolean
  height?: number
  fill?: boolean
  theme?: 'light' | 'dark'
  initialVisibleBars?: number
  showPositionMarkers?: boolean
}

const THEMES = {
  light: {
    background: '#f8f9fa',
    textColor: '#6b7280',
    grid: '#e5e7eb',
    border: '#e5e7eb',
  },
  dark: {
    background: '#0a0c10',
    textColor: '#9ca3af',
    grid: '#2e303a',
    border: '#2e303a',
  },
} as const

function candleRowsToSeriesData(candles: CandleRow[]) {
  const byTime = new Map<number, CandleRow>()
  for (const c of candles) {
    const sec = Math.floor(new Date(c.ts).getTime() / 1000)
    byTime.set(sec, c)
  }
  const times = [...byTime.keys()].sort((a, b) => a - b)
  return times.map((sec) => {
    const c = byTime.get(sec)!
    return {
      time: sec as UTCTimestamp,
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
    }
  })
}

export function PriceChart({
  candles,
  positions = [],
  loading = false,
  height = 360,
  fill = false,
  theme = 'light',
  initialVisibleBars = 96,
  showPositionMarkers = true,
}: Props) {
  const hostRef = useRef<HTMLDivElement>(null)
  const chartRef = useRef<IChartApi | null>(null)
  const seriesRef = useRef<ISeriesApi<'Candlestick'> | null>(null)
  const [overlayMarkers, setOverlayMarkers] = useState<
    Array<{
      id: number
      x: number
      y: number
      text: string
      type: 'long' | 'short'
    }>
  >([])
  const refreshMarkersRef = useRef<(() => void) | null>(null)
  const initialZoomDoneRef = useRef(false)
  const lastBarTimeRef = useRef<UTCTimestamp | null>(null)
  const lastBarCountRef = useRef(0)
  const colors = THEMES[theme]

  useEffect(() => {
    const el = hostRef.current
    if (!el) return undefined

    const pickWidth = () => {
      const w = el.clientWidth
      return w > 0 ? w : el.parentElement?.clientWidth ?? 800
    }
    const pickHeight = () => {
      if (!fill) return height
      const h = el.clientHeight
      return h > 0 ? h : height
    }

    const chart = createChart(el, {
      width: pickWidth(),
      height: pickHeight(),
      autoSize: false,
      layout: {
        attributionLogo: false,
        background: { color: colors.background },
        textColor: colors.textColor,
      },
      grid: {
        vertLines: { color: colors.grid },
        horzLines: { color: colors.grid },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
      },
      timeScale: {
        borderColor: colors.border,
        timeVisible: true,
        secondsVisible: false,
      },
      rightPriceScale: {
        borderColor: colors.border,
      },
    })

    const series = chart.addSeries(CandlestickSeries, {
      upColor: '#22c55e',
      downColor: '#ef4444',
      borderVisible: false,
      wickUpColor: '#22c55e',
      wickDownColor: '#ef4444',
    })

    chartRef.current = chart
    seriesRef.current = series

    const ro = new ResizeObserver(() => {
      const w = el.clientWidth
      const h = pickHeight()
      if (w > 0) chart.applyOptions({ width: w })
      if (fill && h > 0) chart.applyOptions({ height: h })
      refreshMarkersRef.current?.()
    })
    ro.observe(el)
    queueMicrotask(() => {
      const w = pickWidth()
      const h = pickHeight()
      if (w > 0) chart.applyOptions({ width: w })
      if (h > 0) chart.applyOptions({ height: h })
      refreshMarkersRef.current?.()
    })

    const onVisibleRangeChange = () => {
      refreshMarkersRef.current?.()
    }
    chart.timeScale().subscribeVisibleLogicalRangeChange(onVisibleRangeChange)

    return () => {
      ro.disconnect()
      chart.timeScale().unsubscribeVisibleLogicalRangeChange(onVisibleRangeChange)
      chart.remove()
      chartRef.current = null
      seriesRef.current = null
      refreshMarkersRef.current = null
      setOverlayMarkers([])
    }
  }, [height, fill, colors.background, colors.textColor, colors.grid, colors.border])

  useEffect(() => {
    const series = seriesRef.current
    const chart = chartRef.current
    if (!series || !chart) return

    if (candles.length === 0) {
      series.setData([])
      lastBarTimeRef.current = null
      lastBarCountRef.current = 0
      return
    }

    const data = candleRowsToSeriesData(candles)
    const last = data[data.length - 1]
    const prevTime = lastBarTimeRef.current
    if (
      prevTime != null &&
      data.length === lastBarCountRef.current &&
      data.length > 1 &&
      last.time === prevTime
    ) {
      series.update(last)
    } else {
      series.setData(data)
      lastBarTimeRef.current = last.time
      lastBarCountRef.current = data.length
    }
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        if (!initialZoomDoneRef.current && data.length > 0) {
          const bars = Math.max(initialVisibleBars, 20)
          if (data.length > bars) {
            chart.timeScale().setVisibleLogicalRange({
              from: data.length - bars,
              to: data.length,
            })
          } else {
            chart.timeScale().fitContent()
          }
          initialZoomDoneRef.current = true
        }
      })
    })
  }, [candles, initialVisibleBars])

  useEffect(() => {
    const series = seriesRef.current
    const chart = chartRef.current
    const host = hostRef.current
    if (!series || !chart || !host) return

    const refresh = () => {
      if (!showPositionMarkers) {
        setOverlayMarkers([])
        return
      }

      const w = host.clientWidth
      const h = host.clientHeight
      const candleSecs = [...new Set(candles.map((c) => Math.floor(new Date(c.ts).getTime() / 1000)))].sort(
        (a, b) => a - b,
      )
      if (candleSecs.length === 0) {
        setOverlayMarkers([])
        return
      }

      const firstSec = candleSecs[0]
      const lastSec = candleSecs[candleSecs.length - 1]
      const lastCandle = candles[candles.length - 1]
      const lastClose = lastCandle?.close
      const next = positions
        .map((pos, idx) => {
          if (!Number.isFinite(pos.entryPrice) || pos.entryPrice <= 0) return null
          const posSec = Math.floor(pos.openTime / 1000)
          let anchorSec = posSec
          if (posSec < firstSec) {
            anchorSec = firstSec
          } else if (posSec > lastSec) {
            anchorSec = lastSec
          } else {
            for (const s of candleSecs) {
              if (s <= posSec) anchorSec = s
              else break
            }
          }

          const rawX = chart.timeScale().timeToCoordinate(anchorSec as UTCTimestamp)
          const fallbackX = chart.timeScale().timeToCoordinate(lastSec as UTCTimestamp)
          if (rawX == null && fallbackX == null) return null
          const xBase = rawX ?? fallbackX!
          const x = Math.min(Math.max(xBase, 12), Math.max(12, w - 12))

          const rawY = series.priceToCoordinate(pos.entryPrice)
          const fallbackY =
            Number.isFinite(lastClose) && lastClose != null ? series.priceToCoordinate(lastClose) : null
          if (rawY == null && fallbackY == null) return null
          const yBase = rawY ?? fallbackY!
          const stackedY = yBase - (idx % 3) * 18
          const y = Math.min(Math.max(stackedY, 14), Math.max(14, h - 14))

          return {
            id: pos.id,
            x,
            y,
            text: `${pos.type.toUpperCase()} $${pos.stakeUSDT.toFixed(0)} x${pos.leverage}`,
            type: pos.type,
          }
        })
        .filter((m): m is NonNullable<typeof m> => m != null)
      setOverlayMarkers(next)
    }

    refreshMarkersRef.current = refresh
    refresh()
    return () => {
      if (refreshMarkersRef.current === refresh) {
        refreshMarkersRef.current = null
      }
      setOverlayMarkers([])
    }
  }, [positions, candles, showPositionMarkers])

  const showLoadingOverlay = loading && candles.length === 0
  const showEmptyOverlay = !loading && candles.length === 0

  return (
    <div className="relative w-full h-full min-h-0">
      <div
        ref={hostRef}
        className="w-full"
        style={{
          width: '100%',
          height: fill ? '100%' : height,
          minHeight: fill ? 200 : undefined,
        }}
        aria-hidden={showLoadingOverlay || showEmptyOverlay}
      />
      {overlayMarkers.map((m) => (
        <div
          key={m.id}
          className={`absolute pointer-events-none z-20 px-2 py-0.5 rounded text-[10px] font-bold shadow-sm border ${
            m.type === 'long'
              ? 'bg-green-500 text-white border-green-600'
              : 'bg-red-500 text-white border-red-600'
          }`}
          style={{
            left: `${m.x}px`,
            top: `${m.y}px`,
            transform: 'translate(-50%, -130%)',
          }}
        >
          {m.text}
        </div>
      ))}
      {showLoadingOverlay && (
        <div className="absolute inset-0 flex items-center justify-center gap-2 rounded-xl bg-[#f8f9fa]/90 text-[var(--color-text-muted)]">
          <span className="chart-spinner" />
          Загрузка свечей…
        </div>
      )}
      {showEmptyOverlay && (
        <div className="absolute inset-0 flex items-center justify-center px-6 text-center text-sm text-[var(--color-text-muted)] rounded-xl bg-[#f8f9fa]/90">
          Нет свечей в базе — нажмите «Обновить» (запустится сбор и перезагрузка графика).
        </div>
      )}
    </div>
  )
}
