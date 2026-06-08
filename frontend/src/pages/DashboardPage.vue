<template>
  <div>
    <h2 style="margin-bottom:1rem;">仪表盘</h2>
    <StatsCards />

    <!-- K 线图 -->
    <div class="card" style="margin-bottom:1rem;">
      <div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;flex-wrap:wrap;">
        <h3 style="margin:0;">实时行情</h3>
        <SymbolSearch v-model="chartSymbol" style="width:140px;" />
        <span class="current-ticker" :class="tickerDir" v-if="tickerPrice">${{ tickerPrice.toFixed(2) }}</span>
        <div class="interval-group">
          <button v-for="iv in intervals" :key="iv.value" class="interval-btn" :class="{ active: interval === iv.value }" @click="interval = iv.value">{{ iv.label }}</button>
        </div>
      </div>
      <KlineChart :klines="klines" :height="360" />
    </div>

    <div style="display:grid;grid-template-columns:1fr 340px;gap:1rem;margin-bottom:1.5rem;">
      <div style="display:flex;flex-direction:column;gap:1rem;">
        <StrategyStatusPanel />
        <PositionTable :positions="positions" />
        <OrderHistory :orders="orders" />
      </div>
      <TradePanel @trade-done="refresh" />
    </div>
  </div>
</template>
<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue'
import { useApi } from '../composables/useApi'
import StatsCards from '../components/StatsCards.vue'
import StrategyStatusPanel from '../components/StrategyStatusPanel.vue'
import PositionTable from '../components/PositionTable.vue'
import TradePanel from '../components/TradePanel.vue'
import OrderHistory from '../components/OrderHistory.vue'
import KlineChart from '../components/KlineChart.vue'
import SymbolSearch from '../components/SymbolSearch.vue'

const api = useApi()
const positions = ref([])
const orders = ref([])
const klines = ref([])
const chartSymbol = ref('BTCUSDT')
const interval = ref('15m')
const tickerPrice = ref(0)
const tickerDir = ref('')
const intervals = [
  { label: '1m', value: '1m' }, { label: '5m', value: '5m' }, { label: '15m', value: '15m' },
  { label: '1h', value: '1h' }, { label: '4h', value: '4h' }, { label: '1d', value: '1d' },
]
let refreshTimer, klineTimer, tickerTimer

async function refresh() {
  try {
    const [posRes, ordRes] = await Promise.all([
      api.get('/portfolio'),
      api.get('/trades'),
    ])
    positions.value = posRes.data.positions || []
    orders.value = (ordRes.data || []).reverse().slice(0, 10)
  } catch {}
}

async function fetchTicker() {
  try {
    const res = await api.get('/ticker', { params: { symbol: chartSymbol.value } })
    if (res.data?.price) {
      if (tickerPrice.value && res.data.price > tickerPrice.value) tickerDir.value = 'up'
      else if (tickerPrice.value && res.data.price < tickerPrice.value) tickerDir.value = 'down'
      else tickerDir.value = ''
      tickerPrice.value = res.data.price
    }
  } catch {}
}

async function fetchKlines() {
  try {
    const res = await api.get('/klines', { params: { symbol: chartSymbol.value, interval: interval.value, limit: 200 } })
    if (res.data?.length) {
      klines.value = res.data.map(k => ({
        time: k.time,
        open: k.open,
        high: k.high,
        low: k.low,
        close: k.close,
      }))
    }
  } catch {}
}

watch(chartSymbol, () => { fetchKlines(); refresh(); fetchTicker() })
watch(interval, () => { fetchKlines() })

onMounted(() => {
  refresh()
  fetchKlines()
  fetchTicker()
  refreshTimer = setInterval(refresh, 3000)
  klineTimer = setInterval(fetchKlines, 10000)
  tickerTimer = setInterval(fetchTicker, 3000)
})
onUnmounted(() => {
  clearInterval(refreshTimer)
  clearInterval(klineTimer)
  clearInterval(tickerTimer)
})
</script>
<style scoped>
.interval-group { display:flex;gap:2px;margin-left:auto; }
.interval-btn {
  padding:2px 8px; border-radius:4px; border:1px solid #2a2a4a;
  background:#0f0f1a; color:#888; font-size:0.75rem; cursor:pointer;
}
.interval-btn.active { background:#4ecca3; color:#0f0f1a; border-color:#4ecca3; }
.current-ticker {
  font-size:1.1rem; font-weight:600; transition:color 0.3s;
}
.current-ticker.up { color:#4ecca3; animation:flashGreen 0.5s; }
.current-ticker.down { color:#ff6b6b; animation:flashRed 0.5s; }
@keyframes flashGreen { 0% { text-shadow:0 0 8px #4ecca3; } 100% { text-shadow:none; } }
@keyframes flashRed { 0% { text-shadow:0 0 8px #ff6b6b; } 100% { text-shadow:none; } }
</style>
