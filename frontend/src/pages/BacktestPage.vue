<template>
  <div>
    <h2 style="margin-bottom:1rem;">回测</h2>
    <div style="display:grid;grid-template-columns:300px 1fr;gap:1rem;">
      <BacktestForm :running="loading" @run="runBacktest" />
      <div style="display:flex;flex-direction:column;gap:1rem;">
        <div v-if="errMsg" style="color:#ff6b6b;padding:12px;background:#2a1a1a;border-radius:8px;">{{ errMsg }}</div>
        <BacktestReport v-if="report" :report="report" />
        <div v-if="report" class="card">
          <h3 style="margin-bottom:8px;">K线走势与交易点位</h3>
          <BacktestKlineChart :klines="report.klines || []" :trades="report.trades || []" />
        </div>
        <div v-if="report" class="card">
          <h3 style="margin-bottom:8px;">账户权益曲线</h3>
          <EquityCurveChart :data="report.balance_history || []" />
        </div>
        <TradeList :trades="report?.trades || []" />
      </div>
    </div>
  </div>
</template>
<script setup>
import { ref } from 'vue'
import { useApi } from '../composables/useApi'
import BacktestForm from '../components/BacktestForm.vue'
import BacktestReport from '../components/BacktestReport.vue'
import BacktestKlineChart from '../components/BacktestKlineChart.vue'
import EquityCurveChart from '../components/EquityCurveChart.vue'
import TradeList from '../components/TradeList.vue'
const api = useApi()
const report = ref(null)
const loading = ref(false)
const errMsg = ref('')
async function runBacktest(params) {
  loading.value = true
  errMsg.value = ''
  report.value = null
  try {
    const res = await api.post('/backtest', params)
    if (res.data.ok) report.value = res.data.result
    else errMsg.value = res.data.error || '回测失败'
  } catch (e) { errMsg.value = '请求失败: ' + (e.message || e) }
  loading.value = false
}
</script>
