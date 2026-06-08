<template>
  <div class="grid-3">
    <div class="card" v-for="s in stats" :key="s.label">
      <div class="stat-label">{{ s.label }}</div>
      <div class="stat-value" :class="s.color">{{ s.value }}</div>
      <div class="stat-sub" v-if="s.sub">{{ s.sub }}</div>
    </div>
  </div>
</template>
<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useApi } from '../composables/useApi'
const api = useApi()
const stats = ref([
  { label: '总资产', value: '——', color: 'text-green', sub: '' },
  { label: '总收益', value: '——', color: '', sub: '' },
  { label: '持仓数量', value: '——', color: '', sub: '' },
])
let timer

async function load() {
  try {
    const res = await api.get('/portfolio')
    const p = res.data
    stats.value[0].value = '$' + (p.total_equity || 0).toFixed(2)
    stats.value[0].sub = '可用 $' + (p.balance || 0).toFixed(2)
    const ret = p.total_return_pct || 0
    stats.value[1].value = (ret >= 0 ? '+' : '') + ret.toFixed(2) + '%'
    stats.value[1].sub = '$' + (p.total_return || 0).toFixed(2)
    stats.value[1].color = ret >= 0 ? 'text-green' : 'text-red'
    stats.value[2].value = (p.positions || []).length
    stats.value[2].sub = '个持仓'
  } catch {}
}

onMounted(() => {
  load()
  timer = setInterval(load, 3000)
})
onUnmounted(() => clearInterval(timer))
</script>
<style scoped>
.stat-label { font-size: 0.8rem; color: #666; margin-bottom: 4px; }
.stat-value { font-size: 1.5rem; font-weight: 700; }
.stat-sub { font-size: 0.8rem; color: #888; margin-top: 2px; }
</style>
