<template>
  <div class="card">
    <h3 style="margin-bottom:12px;">回测参数</h3>
    <div class="form-row"><label>策略</label><select v-model="params.strategy"><option>trend</option><option>grid</option></select></div>
    <div class="form-row"><label>币种</label><SymbolSearch v-model="params.symbol" /></div>
    <div v-if="params.strategy==='trend'" class="form-row">
      <label>EMA 快线</label><input v-model.number="params.fast_ema" type="number" style="width:70px;" />
      <label>EMA 慢线</label><input v-model.number="params.slow_ema" type="number" style="width:70px;" />
    </div>
    <div v-if="params.strategy==='grid'" class="form-row">
      <label>上界</label><input v-model.number="params.upper" type="number" style="width:90px;" />
      <label>下界</label><input v-model.number="params.lower" type="number" style="width:90px;" />
      <label>网格数</label><input v-model.number="params.grid_count" type="number" style="width:60px;" />
    </div>
    <button class="btn" @click="$emit('run', { ...params })" :disabled="running">{{ running ? '运行中...' : '▶ 运行回测' }}</button>
  </div>
</template>
<script setup>
import { reactive } from 'vue'
import SymbolSearch from './SymbolSearch.vue'
defineProps({ running: Boolean })
defineEmits(['run'])
const params = reactive({ strategy: 'trend', symbol: 'BTCUSDT', fast_ema: 12, slow_ema: 26, upper: 64000, lower: 58000, grid_count: 20 })
</script>
<style scoped>
.form-row { display: flex; gap: 8px; align-items: center; margin-bottom: 10px; flex-wrap: wrap; }
.form-row label { min-width: 70px; font-size: 0.85rem; color: #888; }
select, input { background: #0f0f1a; border: 1px solid #2a2a4a; color: #e0e0e0; padding: 6px 10px; border-radius: 4px; }
.btn { background: #e94560; color: #fff; border: none; padding: 8px 24px; border-radius: 6px; cursor: pointer; margin-top: 8px; }
.btn:disabled { opacity: 0.5; }
</style>
