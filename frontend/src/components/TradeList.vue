<template>
  <div class="card">
    <h3 style="margin-bottom:12px;">交易明细</h3>
    <table v-if="trades.length">
      <thead><tr><th>时间</th><th>方向</th><th>价格</th><th>数量</th><th>手续费</th></tr></thead>
      <tbody>
        <tr v-for="(t, i) in trades" :key="i">
          <td>{{ new Date(t.timestamp * 1000).toLocaleString() }}</td>
          <td :class="t.side==='BUY'?'text-green':'text-red'">{{ t.side }}</td>
          <td>\${{ t.price?.toFixed(2) }}</td><td>{{ t.quantity }}</td><td>\${{ (t.fee || 0).toFixed(4) }}</td>
        </tr>
      </tbody>
    </table>
    <div v-else style="color:#666;padding:20px 0;text-align:center;">暂无交易记录</div>
  </div>
</template>
<script setup>
defineProps({ trades: { type: Array, default: () => [] } })
</script>
