<template>
  <div class="app">
    <nav class="nav">
      <div class="nav-brand">QuantDinger</div>
      <router-link v-for="r in routes" :key="r.path" :to="r.path" class="nav-link">{{ r.meta.title }}</router-link>
      <div class="nav-right">
        <button class="mode-toggle" :class="mode" @click="toggleMode">
          <span class="dot" :class="mode === 'real' ? 'running' : 'warn'"></span>
          {{ mode === 'real' ? '实盘' : '模拟' }}
        </button>
      </div>
    </nav>
    <main class="main"><router-view @mode-changed="fetchMode" /></main>
  </div>
</template>
<script setup>
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useApi } from './composables/useApi'
const routes = useRouter().options.routes
const api = useApi()
const mode = ref('模拟')

async function fetchMode() {
  try {
    const res = await api.get('/status')
    mode.value = res.data.mode || 'simulated'
  } catch {}
}

async function toggleMode() {
  const newMode = mode.value === 'real' ? 'simulated' : 'real'
  try {
    await api.post('/mode', { mode: newMode })
    mode.value = newMode
  } catch {}
}

onMounted(fetchMode)
</script>
<style scoped>
.nav-right { margin-left: auto; display: flex; align-items: center; }
.mode-toggle {
  display: flex; align-items: center; gap: 6px;
  padding: 5px 14px; border-radius: 6px; border: 1px solid #2a2a4a;
  background: #0f0f1a; color: #e0e0e0; cursor: pointer;
  font-size: 0.85rem; white-space: nowrap;
}
.mode-toggle:hover { border-color: #4ecca3; }
.mode-toggle.simulated { border-color: #f0c040; color: #f0c040; }
</style>
