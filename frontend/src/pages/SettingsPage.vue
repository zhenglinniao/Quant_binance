<template>
  <div>
    <h2 style="margin-bottom:1rem;">设置</h2>

    <div v-if="saved" style="color:#4ecca3;padding:10px;background:#1a2e1a;border-radius:8px;margin-bottom:1rem;">✓ 配置已保存，重启后生效</div>
    <div v-if="err" style="color:#ff6b6b;padding:10px;background:#2a1a1a;border-radius:8px;margin-bottom:1rem;">{{ err }}</div>

    <div style="display:grid;grid-template-columns:1fr 1fr;gap:1rem;">
      <!-- Exchange -->
      <div class="card">
        <h3 style="margin-bottom:12px;">交易所</h3>
        <div class="field"><label>API Key</label><input v-model="cfg.exchange.api_key" type="password" /></div>
        <div class="field"><label>Secret</label><input v-model="cfg.exchange.secret" type="password" /></div>
        <div class="field"><label><input v-model="cfg.exchange.testnet" type="checkbox" /> 使用测试网</label></div>
        <div class="field"><label>现货</label><input v-model="cfg.spot.enabled" type="checkbox" /></div>
        <div class="field"><label>U本位合约</label><input v-model="cfg.futures.um_enabled" type="checkbox" /></div>
        <div class="field"><label>币本位合约</label><input v-model="cfg.futures.cm_enabled" type="checkbox" /></div>
      </div>

      <!-- Risk -->
      <div class="card">
        <h3 style="margin-bottom:12px;">风控</h3>
        <div class="field"><label>最大仓位占比</label><input v-model.number="cfg.risk.max_position_pct" type="number" /> %</div>
        <div class="field"><label>最小交易间隔</label><input v-model.number="cfg.risk.min_trade_interval" type="number" /> 秒</div>
        <div class="field"><label>每日最大亏损</label><input v-model.number="cfg.risk.max_daily_loss_pct" type="number" /> %</div>
        <div class="field"><label>每日最大交易</label><input v-model.number="cfg.risk.max_daily_trades" type="number" /></div>
      </div>
    </div>

    <!-- Strategies -->
    <div class="card" style="margin-top:1rem;">
      <h3 style="margin-bottom:12px;">策略</h3>

      <div v-for="(strat, name) in cfg.strategies" :key="name" style="margin-bottom:1rem;padding-bottom:1rem;border-bottom:1px solid #2a2a4a;">
        <div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">
          <strong style="min-width:100px;">{{ name }}</strong>
          <label><input v-model="strat.enabled" type="checkbox" /> 启用</label>
        </div>
        <div class="field" v-if="strat.symbols"><label>币种</label><input v-model="strat.symbols" :placeholder="'用逗号分隔'" style="flex:1;" @input="e => { strat.symbols = e.target.value.split(',').map(s => s.trim()).filter(Boolean) }" /></div>
        <div class="field-row">
          <div class="field" v-for="(v, k) in strat" :key="k" v-show="k !== 'enabled' && k !== 'symbols'">
            <label>{{ k }}</label>
            <input v-model.number="strat[k]" type="number" style="width:80px;" />
          </div>
        </div>
      </div>
    </div>

    <!-- Symbols -->
    <div class="card" style="margin-top:1rem;">
      <h3 style="margin-bottom:12px;">交易币种</h3>
      <div class="field"><label>币种列表</label><input v-model="symbolsStr" placeholder="BTCUSDT, ETHUSDT" /></div>
    </div>

    <!-- Fees -->
    <div class="card" style="margin-top:1rem;">
      <h3 style="margin-bottom:12px;">手续费</h3>
      <div class="field-row">
        <div class="field"><label>现货 Maker</label><input v-model.number="cfg.fees.spot_maker" type="number" step="0.0001" style="width:80px;" /></div>
        <div class="field"><label>现货 Taker</label><input v-model.number="cfg.fees.spot_taker" type="number" step="0.0001" style="width:80px;" /></div>
        <div class="field"><label>U本位 Maker</label><input v-model.number="cfg.fees.um_maker" type="number" step="0.0001" style="width:80px;" /></div>
        <div class="field"><label>U本位 Taker</label><input v-model.number="cfg.fees.um_taker" type="number" step="0.0001" style="width:80px;" /></div>
        <div class="field"><label>币本位 Maker</label><input v-model.number="cfg.fees.cm_maker" type="number" step="0.0001" style="width:80px;" /></div>
        <div class="field"><label>币本位 Taker</label><input v-model.number="cfg.fees.cm_taker" type="number" step="0.0001" style="width:80px;" /></div>
      </div>
    </div>

    <div style="margin-top:1.5rem;">
      <button class="btn" @click="saveCfg" :disabled="saving">{{ saving ? '保存中...' : '💾 保存配置' }}</button>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useApi } from '../composables/useApi'
const api = useApi()

const cfg = reactive({
  exchange: { api_key: '', secret: '', testnet: true },
  spot: { enabled: true },
  futures: { um_enabled: true, cm_enabled: false },
  strategies: {},
  symbols: [],
  fees: {},
  risk: {},
})
const symbolsStr = ref('')
const saved = ref(false)
const saving = ref(false)
const err = ref('')

onMounted(async () => {
  try {
    const res = await api.get('/settings')
    Object.assign(cfg, res.data)
    symbolsStr.value = (cfg.symbols || []).join(', ')
  } catch (e) { err.value = '加载配置失败: ' + (e.message || e) }
})

async function saveCfg() {
  saving.value = true
  err.value = ''
  saved.value = false
  cfg.symbols = symbolsStr.value.split(',').map(s => s.trim()).filter(Boolean)
  try {
    await api.put('/settings', { ...cfg })
    saved.value = true
    setTimeout(() => saved.value = false, 3000)
  } catch (e) { err.value = '保存失败: ' + (e.message || e) }
  saving.value = false
}
</script>

<style scoped>
.field { display:flex; align-items:center; gap:8px; margin-bottom:8px; }
.field label { min-width:120px; font-size:0.85rem; color:#888; }
.field input[type="number"], .field input[type="password"], .field input[type="text"] {
  background: #0f0f1a; border:1px solid #2a2a4a; color:#e0e0e0;
  padding:5px 10px; border-radius:4px;
}
.field input[type="checkbox"] { accent-color:#e94560; }
.field-row { display:flex; flex-wrap:wrap; gap:12px; }
.btn { background:#e94560; color:#fff; border:none; padding:10px 32px; border-radius:6px; cursor:pointer; font-size:1rem; }
.btn:disabled { opacity:0.5; }
</style>
