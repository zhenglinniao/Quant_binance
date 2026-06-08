<template>
  <div ref="chartContainer" :style="{ width: '100%', height: height + 'px' }"></div>
</template>
<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { createChart, ColorType } from 'lightweight-charts'

const props = defineProps({ klines: { type: Array, default: () => [] }, height: { type: Number, default: 500 } })
const chartContainer = ref(null)
let chart, candleSeries, ema12Series, ema26Series

function calcEMA(prices, period) {
  if (prices.length < period) return prices.map(() => 0)
  const k = 2 / (period + 1)
  const result = new Array(prices.length).fill(0)
  let ema = prices.slice(0, period).reduce((a, b) => a + b, 0) / period
  for (let i = 0; i < prices.length; i++) {
    if (i < period - 1) continue
    if (i === period - 1) result[i] = ema
    else { ema = prices[i] * k + ema * (1 - k); result[i] = Math.round(ema * 100) / 100 }
  }
  return result
}

function updateChart(klines) {
  if (!candleSeries || !klines || !klines.length) return
  try {
    const candles = klines.map(k => ({
      time: k.time,
      open: k.open,
      high: k.high,
      low: k.low,
      close: k.close,
    }))
    candleSeries.setData(candles)

    const closes = klines.map(k => k.close)
    const e12 = calcEMA(closes, 12)
    const e26 = calcEMA(closes, 26)
    const ema12data = []
    const ema26data = []
    klines.forEach((k, i) => {
      if (e12[i] > 0) ema12data.push({ time: k.time, value: e12[i] })
      if (e26[i] > 0) ema26data.push({ time: k.time, value: e26[i] })
    })
    if (ema12data.length) ema12Series.setData(ema12data)
    if (ema26data.length) ema26Series.setData(ema26data)

    chart.timeScale().fitContent()
  } catch (e) {
    console.error('Chart update error:', e)
  }
}

onMounted(() => {
  chart = createChart(chartContainer.value, {
    layout: { background: { type: ColorType.Solid, color: '#1a1a2e' }, textColor: '#888' },
    grid: { vertLines: { color: '#2a2a4a' }, horzLines: { color: '#2a2a4a' } },
    crosshair: { mode: 0 },
    timeScale: { borderColor: '#2a2a4a' },
    rightPriceScale: { borderColor: '#2a2a4a' },
  })
  candleSeries = chart.addCandlestickSeries({
    upColor: '#4ecca3', downColor: '#ff6b6b',
    borderUpColor: '#4ecca3', borderDownColor: '#ff6b6b',
    wickUpColor: '#4ecca3', wickDownColor: '#ff6b6b',
  })
  ema12Series = chart.addLineSeries({ color: '#e94560', lineWidth: 1, title: 'EMA12' })
  ema26Series = chart.addLineSeries({ color: '#f0c040', lineWidth: 1, title: 'EMA26' })
  // If data already available, render it
  if (props.klines.length) {
    nextTick(() => updateChart(props.klines))
  }
})

onUnmounted(() => { if (chart) chart.remove() })

watch(() => props.klines, (val) => {
  if (val && val.length) {
    nextTick(() => updateChart(val))
  }
}, { deep: false })
</script>
