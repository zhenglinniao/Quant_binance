<template>
  <div class="card">
    <h3 style="margin-bottom:12px;">
      策略管理
      <button class="refresh-btn" @click="fetchStrategies" title="刷新">↻</button>
    </h3>
    <div v-for="s in strategies" :key="s.name" class="strategy-wrapper">
      <div class="strategy-header" @click="toggleExpand(s.name)">
        <div class="strategy-info">
          <span class="dot" :class="s.running ? 'running' : ''"></span>
          <strong>{{ s.short_name || s.name }}</strong>
          <span class="mode-tag" :class="s.mode">{{ s.mode === 'real' ? '实盘' : '模拟' }}</span>
          <span class="strategy-detail" v-if="s.status?.last_signal">{{ s.status.last_signal }}</span>
          <span class="strategy-detail muted" v-else>等待信号</span>
        </div>
        <div class="strategy-actions">
          <span class="tag balance-tag">${{ s.balance?.toFixed(2) || '1000.00' }}</span>
          <span class="pnl-text" :class="(s.pnl || 0) >= 0 ? 'text-green' : 'text-red'">
            {{ (s.pnl_pct || 0) >= 0 ? '+' : '' }}{{ (s.pnl_pct || 0).toFixed(2) }}%
          </span>
          <span class="tag" v-if="(s.short_name || s.name) === 'Trend' && s.running">
            {{ hasPosition(s.position) ? '持仓中' : '等待信号' }}
          </span>
          <span class="tag grid-tag" v-if="(s.short_name || s.name) === 'Grid' && s.running">
            挂单 {{ s.grid_pending || 0 }}/{{ s.grid_total || 20 }}
          </span>
          <span class="trade-count" v-if="s.status?.trades > 0">{{ s.status.trades }}笔</span>
          <button v-if="!s.running" class="ctrl-btn start" @click.stop="startStrategy(s.name)">启动</button>
          <button v-else class="ctrl-btn stop" @click.stop="stopStrategy(s.name)">停止</button>
          <span class="expand-icon">{{ expanded[s.name] ? '▼' : '▶' }}</span>
        </div>
      </div>
      <!-- Expanded detail -->
      <div v-if="expanded[s.name]" class="strategy-detail-panel">
        <div class="portfolio-card" v-if="strategyData[s.name]">
          <div class="metric">
            <span class="metric-label">余额</span>
            <span class="metric-value">${{ (strategyData[s.name]?.portfolio?.balance ?? 0).toFixed(2) }}</span>
          </div>
          <div class="metric">
            <span class="metric-label">总资产</span>
            <span class="metric-value">${{ (strategyData[s.name]?.portfolio?.total_equity ?? 0).toFixed(2) }}</span>
          </div>
          <div class="metric">
            <span class="metric-label">收益率</span>
            <span class="metric-value" :class="(strategyData[s.name]?.portfolio?.total_return_pct ?? 0) >= 0 ? 'text-green' : 'text-red'">
              {{ (strategyData[s.name]?.portfolio?.total_return_pct ?? 0) >= 0 ? '+' : '' }}{{ (strategyData[s.name]?.portfolio?.total_return_pct ?? 0).toFixed(2) }}%
            </span>
          </div>
          <div class="metric">
            <span class="metric-label">收益</span>
            <span class="metric-value" :class="(strategyData[s.name]?.portfolio?.total_return ?? 0) >= 0 ? 'text-green' : 'text-red'">
              ${{ (strategyData[s.name]?.portfolio?.total_return ?? 0).toFixed(2) }}
            </span>
          </div>
        </div>
        <div class="section-title" v-if="s.grid_orders?.length">挂单 ({{ s.grid_orders.length }})</div>
        <table class="data-table" v-if="s.grid_orders?.length">
          <thead>
            <tr>
              <th>层级</th>
              <th>价格</th>
              <th>方向</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="o in s.grid_orders" :key="o.level">
              <td>#{{ o.level }}</td>
              <td>${{ o.price.toFixed(2) }}</td>
              <td>
                <span :class="o.side === 'BUY' ? 'text-green' : 'text-red'">
                  {{ o.side === 'BUY' ? '买入' : '卖出' }}
                </span>
              </td>
            </tr>
          </tbody>
        </table>
        <div class="section-title" v-if="strategyData[s.name]?.portfolio?.positions?.length">持仓</div>
        <table class="data-table" v-if="strategyData[s.name]?.portfolio?.positions?.length">
          <thead>
            <tr>
              <th>币种</th>
              <th>方向</th>
              <th>数量</th>
              <th>入场价</th>
              <th>现价</th>
              <th>市值</th>
              <th>盈亏</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="p in strategyData[s.name].portfolio.positions" :key="p.symbol">
              <td>{{ p.symbol }}</td>
              <td>{{ p.side }}</td>
              <td>{{ p.quantity }}</td>
              <td>${{ p.entry_price }}</td>
              <td>${{ p.current_price }}</td>
              <td>${{ p.market_value }}</td>
              <td :class="(p.unrealized_pnl || 0) >= 0 ? 'text-green' : 'text-red'">
                {{ (p.unrealized_pnl || 0) >= 0 ? '+' : '' }}${{ Math.abs(p.unrealized_pnl || 0).toFixed(2) }}
              </td>
            </tr>
          </tbody>
        </table>
        <div class="section-title" v-if="strategyData[s.name]?.trades?.length">最近交易</div>
        <table class="data-table" v-if="strategyData[s.name]?.trades?.length">
          <thead>
            <tr>
              <th>时间</th>
              <th>方向</th>
              <th>数量</th>
              <th>价格</th>
              <th>状态</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="t in strategyData[s.name].trades" :key="t.order_id">
              <td>{{ formatTime(t.created_at) }}</td>
              <td :class="t.side === 'BUY' ? 'text-green' : 'text-red'">{{ t.side }}</td>
              <td>{{ t.quantity }}</td>
              <td>${{ t.price?.toFixed(2) }}</td>
              <td>{{ t.status }}</td>
            </tr>
          </tbody>
        </table>
        <div class="empty-state" v-if="!strategyData[s.name]?.portfolio?.positions?.length && !strategyData[s.name]?.trades?.length">
          暂无交易数据
        </div>
      </div>
    </div>
    <div v-if="!strategies.length" style="color:#666;padding:20px 0;text-align:center;">暂无策略配置</div>
  </div>
</template>
<script setup>
import { ref, onMounted, onUnmounted, reactive } from 'vue'
import { useApi } from '../composables/useApi'
const api = useApi()
const strategies = ref([])
const expanded = reactive({})
const strategyData = reactive({})
let mainTimer
const detailTimers = {}

async function fetchStrategies() {
  try {
    const res = await api.get('/strategies')
    strategies.value = res.data
  } catch {}
}

function hasPosition(pos) {
  if (!pos) return false
  return Object.values(pos).some(v => v !== null)
}

async function startStrategy(name) {
  try {
    await api.post(`/strategies/${name}/start`)
    await fetchStrategies()
  } catch {}
}

async function stopStrategy(name) {
  try {
    await api.post(`/strategies/${name}/stop`)
    await fetchStrategies()
  } catch {}
}

function toggleExpand(name) {
  expanded[name] = !expanded[name]
  if (expanded[name]) {
    fetchDetail(name)
    detailTimers[name] = setInterval(() => fetchDetail(name), 3000)
  } else {
    clearInterval(detailTimers[name])
    delete detailTimers[name]
  }
}

async function fetchDetail(name) {
  try {
    const [portfolioRes, tradesRes] = await Promise.all([
      api.get(`/strategies/${name}/portfolio`),
      api.get(`/strategies/${name}/trades`),
    ])
    strategyData[name] = {
      portfolio: portfolioRes.data,
      trades: tradesRes.data,
    }
  } catch {}
}

function formatTime(ts) {
  if (!ts) return ''
  const d = new Date(ts * 1000)
  return d.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

onMounted(() => {
  fetchStrategies()
  mainTimer = setInterval(fetchStrategies, 5000)
})
onUnmounted(() => {
  clearInterval(mainTimer)
  Object.values(detailTimers).forEach(t => clearInterval(t))
})
</script>
<style scoped>
.strategy-wrapper { border-bottom: 1px solid #2a2a4a; }
.strategy-wrapper:last-child { border: none; }
.strategy-header {
  display: flex; justify-content: space-between; align-items: center;
  padding: 10px 0; font-size: 0.85rem; cursor: pointer;
}
.strategy-header:hover { background: rgba(255,255,255,0.02); }
.strategy-info { display: flex; align-items: center; gap: 8px; flex:1; min-width:0; }
.strategy-actions { display: flex; align-items: center; gap: 8px; flex-shrink:0; }
.dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: #333; flex-shrink:0; }
.dot.running { background: #4ecca3; animation: pulse 1.5s infinite; }
@keyframes pulse { 0% { box-shadow: 0 0 0 0 rgba(78,204,163,0.6); } 70% { box-shadow: 0 0 0 6px rgba(78,204,163,0); } }
.strategy-detail { color:#888; font-size:0.78rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
.strategy-detail.muted { color:#555; font-style:italic; }
.tag { padding:1px 8px; border-radius:4px; font-size:0.75rem; color:#4ecca3; background:#1a2e1a; border:1px solid #2a4a2a; }
.grid-tag { color:#f0c040; background:#2a2a1a; border-color:#4a4a2a; }
.balance-tag { color:#888; background:#1a1a2e; border-color:#2a2a4a; }
.mode-tag { padding:0 6px; border-radius:3px; font-size:0.7rem; font-weight:600; }
.mode-tag.simulated { color:#f0c040; background:#2a2a1a; border:1px solid #4a4a2a; }
.mode-tag.real { color:#4ecca3; background:#1a2e1a; border:1px solid #2a4a2a; }
.pnl-text { font-size:0.82rem; font-weight:600; }
.trade-count { color:#888; font-size:0.78rem; }
.ctrl-btn {
  padding:3px 12px; border-radius:4px; border:1px solid #2a2a4a;
  font-size:0.75rem; cursor:pointer;
}
.ctrl-btn.start { background:#1a3a1a; color:#4ecca3; border-color:#4ecca3; }
.ctrl-btn.start:hover { background:#2a5a2a; }
.ctrl-btn.stop { background:#3a1a1a; color:#ff6b6b; border-color:#ff6b6b; }
.ctrl-btn.stop:hover { background:#5a2a2a; }
.refresh-btn {
  background:transparent; border:none; color:#666; cursor:pointer;
  font-size:1rem; float:right;
}
.refresh-btn:hover { color:#e0e0e0; }
.expand-icon { color:#555; font-size:0.7rem; margin-left:4px; }

/* Expanded detail panel */
.strategy-detail-panel {
  padding: 0 0 12px 16px; border-top: 1px solid #2a2a4a;
}
.portfolio-card {
  display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px;
  padding: 10px 0;
}
.metric { display: flex; flex-direction: column; gap: 2px; }
.metric-label { font-size:0.7rem; color:#666; }
.metric-value { font-size:0.9rem; font-weight:600; color:#e0e0e0; }
.section-title { font-size:0.78rem; color:#888; margin: 8px 0 4px; font-weight:600; }
.data-table { width:100%; border-collapse:collapse; font-size:0.75rem; }
.data-table th { text-align:left; color:#666; padding:4px 6px; border-bottom:1px solid #2a2a4a; font-weight:400; }
.data-table td { padding:4px 6px; color:#ccc; }
.data-table tbody tr:hover { background:rgba(255,255,255,0.03); }
.text-green { color:#4ecca3 !important; }
.text-red { color:#ff6b6b !important; }
.empty-state { color:#555; font-size:0.78rem; padding:12px 0; text-align:center; font-style:italic; }
</style>
