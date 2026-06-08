<template>
  <div class="card">
    <h3 style="margin-bottom:12px;">当前持仓</h3>
    <table v-if="positions.length">
      <thead><tr><th>币种</th><th>方向</th><th>数量</th><th>入场价</th><th>现价</th><th>市值</th><th>盈亏</th></tr></thead>
      <tbody>
        <tr v-for="p in positions" :key="p.symbol">
          <td>{{ p.symbol }}</td>
          <td><span :class="p.side === 'LONG' ? 'text-green' : 'text-red'">{{ p.side }}</span></td>
          <td>{{ p.quantity }}</td>
          <td>${{ p.entry_price?.toFixed(2) }}</td>
          <td>${{ p.current_price?.toFixed(2) }}</td>
          <td>${{ p.market_value?.toFixed(2) }}</td>
          <td :class="(p.unrealized_pnl || 0) >= 0 ? 'text-green' : 'text-red'">
            {{ (p.unrealized_pnl || 0) >= 0 ? '+' : '' }}{{ p.unrealized_pnl?.toFixed(2) }}
            ({{ (p.pnl_pct || 0) >= 0 ? '+' : '' }}{{ p.pnl_pct?.toFixed(2) }}%)
          </td>
        </tr>
      </tbody>
    </table>
    <div v-else style="color:#666;padding:20px 0;text-align:center;">暂无持仓</div>
  </div>
</template>
<script setup>
defineProps({ positions: { type: Array, default: () => [] } })
</script>
