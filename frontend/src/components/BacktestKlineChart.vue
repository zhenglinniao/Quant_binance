<template>
  <div ref="container" style="width:100%;height:400px;"></div>
</template>
<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { createChart, ColorType } from 'lightweight-charts'

const props = defineProps({
  klines: { type: Array, default: () => [] },
  trades: { type: Array, default: () => [] },
})
const container = ref(null)
let chart, candleSeries

function buildChart() {
  if (!props.klines.length || !container.value) return
  if (!chart) {
    chart = createChart(container.value, {
      layout: { background: { type: ColorType.Solid, color: '#1a1a2e' }, textColor: '#888' },
      grid: { vertLines: { color: '#2a2a4a' }, horzLines: { color: '#2a2a4a' } },
      timeScale: { borderColor: '#2a2a4a' },
      rightPriceScale: { borderColor: '#2a2a4a' },
    })
    candleSeries = chart.addCandlestickSeries({
      upColor: '#4ecca3', downColor: '#ff6b6b',
      borderUpColor: '#4ecca3', borderDownColor: '#ff6b6b',
      wickUpColor: '#4ecca3', wickDownColor: '#ff6b6b',
    })
  }

  const candles = props.klines.map(k => ({
    time: k.time, open: k.open, high: k.high, low: k.low, close: k.close,
  }))
  candleSeries.setData(candles)

  if (props.trades.length) {
    const markers = props.trades.map(t => ({
      time: t.timestamp,
      position: t.side === 'BUY' ? 'belowBar' : 'aboveBar',
      color: t.side === 'BUY' ? '#4ecca3' : '#ff6b6b',
      shape: t.side === 'BUY' ? 'arrowUp' : 'arrowDown',
      text: `${t.side} $${t.price?.toFixed(0)}`,
    }))
    candleSeries.setMarkers(markers)
  }

  chart.timeScale().fitContent()
}

onMounted(() => { nextTick(buildChart) })
onUnmounted(() => chart?.remove())
watch(() => props.klines, () => nextTick(buildChart), { deep: false })
</script>
