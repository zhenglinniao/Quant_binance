<template>
  <div class="symbol-search" ref="wrapper">
    <input
      ref="input"
      type="text"
      :value="modelValue"
      @input="onInput"
      @focus="open"
      @keydown="onKeydown"
      placeholder="搜索币种..."
      class="search-input"
    />
    <ul v-if="showDropdown && filtered.length" class="dropdown">
      <li
        v-for="(s, i) in filtered"
        :key="s"
        :class="{ active: i === highlightIdx }"
        @mousedown.prevent="select(s)"
      >{{ s }}</li>
    </ul>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useApi } from '../composables/useApi'

const props = defineProps({ modelValue: { type: String, default: '' } })
const emit = defineEmits(['update:modelValue'])

const api = useApi()
const input = ref(null)
const wrapper = ref(null)
const showDropdown = ref(false)
const highlightIdx = ref(0)
const query = ref('')
const allSymbols = ref([])

onMounted(async () => {
  try {
    const res = await api.get('/symbols')
    allSymbols.value = res.data
  } catch {}
  document.addEventListener('mousedown', onClickOutside)
})
onUnmounted(() => document.removeEventListener('mousedown', onClickOutside))

const filtered = computed(() => {
  const q = query.value.toUpperCase()
  if (!q) return allSymbols.value.slice(0, 100)
  return allSymbols.value.filter(s => s.includes(q)).slice(0, 100)
})

function onClickOutside(e) {
  if (wrapper.value && !wrapper.value.contains(e.target)) showDropdown.value = false
}

function open() {
  query.value = ''
  showDropdown.value = true
  highlightIdx.value = 0
}

function onInput(e) {
  query.value = e.target.value
  showDropdown.value = true
  highlightIdx.value = 0
}

function onKeydown(e) {
  if (!showDropdown.value) return
  if (e.key === 'ArrowDown') { e.preventDefault(); highlightIdx.value = Math.min(highlightIdx.value + 1, filtered.value.length - 1) }
  else if (e.key === 'ArrowUp') { e.preventDefault(); highlightIdx.value = Math.max(highlightIdx.value - 1, 0) }
  else if (e.key === 'Enter' && filtered.value[highlightIdx.value]) { select(filtered.value[highlightIdx.value]) }
  else if (e.key === 'Escape') { showDropdown.value = false }
}

function select(sym) {
  emit('update:modelValue', sym)
  query.value = sym
  showDropdown.value = false
}
</script>

<style scoped>
.symbol-search { position: relative; }
.search-input {
  background: #0f0f1a; border: 1px solid #2a2a4a; color: #e0e0e0;
  padding: 6px 12px; border-radius: 6px; font-size: 0.9rem; width: 160px;
  outline: none;
}
.search-input:focus { border-color: #e94560; }
.dropdown {
  position: absolute; top: 100%; left: 0; z-index: 100;
  background: #1a1a2e; border: 1px solid #2a2a4a; border-radius: 6px;
  max-height: 300px; overflow-y: auto; min-width: 160px;
  margin: 4px 0 0; padding: 4px 0; list-style: none;
}
.dropdown li {
  padding: 6px 14px; cursor: pointer; font-size: 0.85rem; color: #ccc;
}
.dropdown li:hover, .dropdown li.active { background: #e94560; color: #fff; }
</style>
