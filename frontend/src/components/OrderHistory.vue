<template>
  <div class="card">
    <h3 style="margin-bottom:12px;">最近订单</h3>
    <table v-if="orders.length">
      <thead><tr><th>时间</th><th>币种</th><th>方向</th><th>数量</th><th>价格</th><th>状态</th></tr></thead>
      <tbody>
        <tr v-for="o in orders" :key="o.order_id">
          <td style="font-size:0.8rem;">{{ new Date(o.created_at * 1000).toLocaleTimeString() }}</td>
          <td>{{ o.symbol }}</td>
          <td :class="o.side==='BUY'?'text-green':'text-red'">{{ o.side }}</td>
          <td>{{ o.quantity }}</td>
          <td>${{ o.price?.toFixed(2) }}</td>
          <td><span :class="o.status==='FILLED'?'text-green':'text-red'">{{ o.status }}</span></td>
        </tr>
      </tbody>
    </table>
    <div v-else style="color:#666;padding:20px 0;text-align:center;">暂无交易记录</div>
  </div>
</template>
<script setup>
defineProps({ orders: { type: Array, default: () => [] } })
</script>
