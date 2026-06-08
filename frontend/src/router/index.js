import { createRouter, createWebHistory } from 'vue-router'
import DashboardPage from '../pages/DashboardPage.vue'
import ChartsPage from '../pages/ChartsPage.vue'
import BacktestPage from '../pages/BacktestPage.vue'
import SettingsPage from '../pages/SettingsPage.vue'

const routes = [
  { path: '/', component: DashboardPage, meta: { title: '📊 仪表盘' } },
  { path: '/charts', component: ChartsPage, meta: { title: '📈 K线分析' } },
  { path: '/backtest', component: BacktestPage, meta: { title: '🔬 回测' } },
  { path: '/settings', component: SettingsPage, meta: { title: '⚙️ 设置' } },
]

export default createRouter({ history: createWebHistory(), routes })
