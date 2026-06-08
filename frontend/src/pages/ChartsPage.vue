<template>
  <div>
    <h2 style="margin-bottom:1rem;">K线分析</h2>
    <div style="display:flex;gap:8px;margin-bottom:1rem;flex-wrap:wrap;align-items:center;">
      <SymbolSearch v-model="symbol" />
      <span v-for="tf in timeframes" :key="tf" class="chip" :class="{ active: tf === timeframe }" @click="timeframe = tf">{{ tf }}</span>
    </div>
    <div v-if="errMsg" style="color:#ff6b6b;padding:12px;background:#2a1a1a;border-radius:8px;margin-bottom:1rem;">{{ errMsg }}</div>
    <KlineChart :klines="klines" />
    <div v-if="loading" style="text-align:center;padding:40px;color:#666;">加载中...</div>
  </div>
</template>
<script setup>
import { ref, watch, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
import KlineChart from '../components/KlineChart.vue'
import SymbolSearch from '../components/SymbolSearch.vue'
const api = useApi()
const timeframes = ['1h', '4h', '1d']
const symbol = ref('BTCUSDT')
const timeframe = ref('1d')
const klines = ref([])
const loading = ref(true)
const errMsg = ref('')

async function loadKlines() {
  loading.value = true
  errMsg.value = ''
  try {
    const res = await api.get('/klines', { params: { symbol: symbol.value, limit: 200 } })
    klines.value = res.data
  } catch (e) { errMsg.value = '加载K线数据失败: ' + (e.message || e) }
  loading.value = false
}
watch([symbol, timeframe], loadKlines)
onMounted(loadKlines)
</script>
<style scoped>
.chip { background: #2a2a4a; padding: 4px 14px; border-radius: 6px; font-size: 0.85rem; cursor: pointer; }
.chip.active { background: #e94560; color: #fff; }
</style>
