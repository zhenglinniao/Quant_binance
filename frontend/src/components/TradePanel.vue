<template>
  <div class="trade-panel card">
    <h3 style="margin-bottom:12px;">手动交易</h3>

    <div class="row"><label>币种</label><SymbolSearch v-model="symbol" /></div>

    <div class="row">
      <label>方向</label>
      <div class="side-group">
        <button class="side-btn" :class="{ active: side==='BUY' }" @click="side='BUY'">买入</button>
        <button class="side-btn sell" :class="{ active: side==='SELL' }" @click="side='SELL'">卖出</button>
      </div>
    </div>

    <div class="row"><label>数量</label><input v-model.number="quantity" type="number" step="0.001" placeholder="0.001" /></div>

    <div class="row" v-if="price">
      <label>实时价</label>
      <span class="live-price" :class="priceDirection">${{ price.toFixed(2) }}</span>
    </div>

    <div v-if="estimated" class="row" style="color:#888;font-size:0.85rem;">
      <label>预估金额</label><span>${{ estimated.toFixed(2) }}</span>
    </div>

    <div v-if="errMsg" style="color:#ff6b6b;padding:8px;background:#2a1a1a;border-radius:6px;margin:8px 0;">{{ errMsg }}</div>
    <div v-if="successMsg" style="color:#4ecca3;padding:8px;background:#1a2e1a;border-radius:6px;margin:8px 0;">{{ successMsg }}</div>

    <button class="trade-btn" :class="side.toLowerCase()" @click="submitTrade" :disabled="trading">
      {{ trading ? '提交中...' : (side === 'BUY' ? '买入' : '卖出') + ' ' + symbol }}
    </button>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { useApi } from '../composables/useApi'
import SymbolSearch from './SymbolSearch.vue'

const api = useApi()
const emit = defineEmits(['update:modelValue', 'trade-done'])
const symbol = ref('BTCUSDT')
const side = ref('BUY')
const quantity = ref(0.001)
const price = ref(0)
const prevPrice = ref(0)
const priceDirection = ref('') // 'up' | 'down' | ''
const trading = ref(false)
const errMsg = ref('')
const successMsg = ref('')
const currentMode = ref('real')

const estimated = computed(() => quantity.value * price.value)

async function fetchPrice() {
  try {
    const res = await api.get('/ticker', { params: { symbol: symbol.value } })
    if (res.data?.price) {
      prevPrice.value = price.value
      if (price.value && res.data.price > price.value) priceDirection.value = 'up'
      else if (price.value && res.data.price < price.value) priceDirection.value = 'down'
      else priceDirection.value = ''
      price.value = res.data.price
    }
  } catch {
    // fallback to klines close price
    try {
      const res = await api.get('/klines', { params: { symbol: symbol.value, limit: 1 } })
      if (res.data?.length) price.value = res.data[0].close
    } catch {}
  }
}

async function fetchMode() {
  try {
    const res = await api.get('/status')
    currentMode.value = res.data.mode || 'real'
  } catch {}
}

watch(symbol, () => { fetchPrice(); restartPriceTimer() })
fetchPrice()
fetchMode()

let priceTimer
function restartPriceTimer() {
  clearInterval(priceTimer)
  priceTimer = setInterval(fetchPrice, 3000)
}
restartPriceTimer()

async function submitTrade() {
  if (!quantity.value || quantity.value <= 0) { errMsg.value = '请输入数量'; return }
  trading.value = true
  errMsg.value = ''
  successMsg.value = ''
  try {
    const res = await api.post('/trade', {
      symbol: symbol.value,
      side: side.value,
      quantity: quantity.value,
    })
    if (res.data.ok) {
      const modeLabel = currentMode.value === 'real' ? '实盘' : '模拟'
      successMsg.value = `[${modeLabel}] ${side.value === 'BUY' ? '买入' : '卖出'} ${quantity.value} ${symbol.value} @ $${res.data.order.price.toFixed(2)}`
      if (res.data.order.fallback) successMsg.value += ' ⚠️ 已降级为模拟交易'
      emit('trade-done')
      fetchMode()
      setTimeout(() => successMsg.value = '', 5000)
    } else {
      errMsg.value = res.data.error || '交易失败'
    }
  } catch (e) { errMsg.value = '请求失败: ' + (e.message || e) }
  trading.value = false
}
</script>

<style scoped>
.trade-panel { max-width: 340px; }
.row { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; }
.row > label { min-width: 50px; font-size: 0.85rem; color: #888; }
.side-group { display: flex; gap: 4px; }
.side-btn {
  padding: 5px 18px; border-radius: 6px; border: 1px solid #2a2a4a;
  background: #0f0f1a; color: #e0e0e0; cursor: pointer;
}
.side-btn.active { background: #4ecca3; color: #0f0f1a; border-color: #4ecca3; }
.side-btn.sell.active { background: #ff6b6b; border-color: #ff6b6b; }
input[type="number"] {
  background: #0f0f1a; border: 1px solid #2a2a4a; color: #e0e0e0;
  padding: 5px 10px; border-radius: 4px; width: 120px;
}
.trade-btn {
  width: 100%; padding: 10px; border: none; border-radius: 6px;
  font-size: 1rem; cursor: pointer; margin-top: 8px;
}
.trade-btn.buy { background: #4ecca3; color: #0f0f1a; }
.trade-btn.sell { background: #ff6b6b; color: #fff; }
.trade-btn:disabled { opacity: 0.5; }
.live-price {
  font-size: 1.1rem; font-weight: 600; transition: color 0.3s;
}
.live-price.up { color: #4ecca3; animation: flashGreen 0.5s; }
.live-price.down { color: #ff6b6b; animation: flashRed 0.5s; }
@keyframes flashGreen { 0% { text-shadow: 0 0 8px #4ecca3; } 100% { text-shadow: none; } }
@keyframes flashRed { 0% { text-shadow: 0 0 8px #ff6b6b; } 100% { text-shadow: none; } }
</style>
