<template>
  <div ref="container" style="width:100%;height:300px;"></div>
</template>
<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { createChart, ColorType } from 'lightweight-charts'
const props = defineProps({ data: { type: Array, default: () => [] } })
const container = ref(null)
let chart, series

function draw() {
  if (!chart || !props.data?.length) return
  series.setData(props.data.map((v, i) => ({ time: i, value: Math.round(v * 100) / 100 })))
  chart.timeScale().fitContent()
}

onMounted(() => {
  chart = createChart(container.value, {
    layout: { background: { type: ColorType.Solid, color: '#1a1a2e' }, textColor: '#888' },
    grid: { vertLines: { color: '#2a2a4a' }, horzLines: { color: '#2a2a4a' } },
    timeScale: { borderColor: '#2a2a4a' },
    rightPriceScale: { borderColor: '#2a2a4a' },
  })
  series = chart.addLineSeries({ color: '#4ecca3', lineWidth: 2 })
  nextTick(draw)
})
onUnmounted(() => chart?.remove())
watch(() => props.data, () => nextTick(draw), { deep: false })
</script>
