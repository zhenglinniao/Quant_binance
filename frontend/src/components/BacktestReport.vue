<template>
  <div class="card">
    <h3 style="margin-bottom:12px;">回测结果</h3>
    <div class="grid-3">
      <div><div class="stat-label">总收益率</div><div :class="report.total_return >= 0 ? 'text-green' : 'text-red'" style="font-size:1.3rem;font-weight:700;">{{ report.total_return_pct?.toFixed(2) }}%</div></div>
      <div><div class="stat-label">胜率</div><div style="font-size:1.3rem;font-weight:700;">{{ report.win_rate?.toFixed(1) }}%</div></div>
      <div><div class="stat-label">交易次数</div><div style="font-size:1.3rem;font-weight:700;">{{ report.total_trades }}</div></div>
      <div><div class="stat-label">最大回撤</div><div style="font-size:1.3rem;font-weight:700;color:#f0c040;">{{ (report.max_drawdown || 0).toFixed(2) }}%</div></div>
      <div><div class="stat-label">夏普比率</div><div style="font-size:1.3rem;font-weight:700;">{{ (report.sharpe_ratio || 0).toFixed(2) }}</div></div>
      <div><div class="stat-label">手续费</div><div style="font-size:1.3rem;font-weight:700;">\${{ (report.total_fees || 0).toFixed(2) }}</div></div>
    </div>
  </div>
</template>
<script setup>
defineProps({ report: Object })
</script>
<style scoped>
.stat-label { font-size: 0.8rem; color: #666; margin-bottom: 4px; }
</style>
