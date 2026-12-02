<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { api, ApiError, relPath } from '@/api/http'
import type { InventoryItem, Paginated } from '@/api/types'
import { useAuth } from '@/stores/auth'
import InventoryForm from '@/components/InventoryForm.vue'

const auth = useAuth()
const items = ref<InventoryItem[]>([]), next = ref<string | null>(null), search = ref(''), category = ref('')
const loading = ref(true), error = ref('')
const canEdit = computed(() => auth.canWorkIn('inventario', 'mantenimiento'))
const CATS = [['instrument', 'Instrumentos'], ['music_stand', 'Atriles'], ['percussion', 'Percusión'], ['instrument_support', 'Soportes'], ['acoustic_screen', 'Pantallas acústicas'], ['other', 'Otros']]
const CONDS = [['good', 'Bueno'], ['fair', 'Aceptable'], ['needs_repair', 'Necesita reparación'], ['in_repair', 'En reparación'], ['retired', 'Dado de baja']]

async function load(path?: string, append = false) {
  loading.value = true; error.value = ''
  try {
    const page = await api<Paginated<InventoryItem>>(path ?? `/inventory/items/?search=${encodeURIComponent(search.value)}&category=${category.value}`)
    items.value = append ? [...items.value, ...page.results] : page.results; next.value = page.next
  } catch (e) { error.value = e instanceof ApiError ? e.detail : 'No se pudo cargar el inventario.' }
  finally { loading.value = false }
}
async function setCondition(it: InventoryItem, condition: string) {
  error.value = ''
  try { Object.assign(it, await api<InventoryItem>(`/inventory/items/${it.id}/`, { method: 'PATCH', json: { condition } })) }
  catch (e) { error.value = e instanceof ApiError ? e.detail : 'No se pudo actualizar.'; await load() }
}
let t: ReturnType<typeof setTimeout>
watch([search, category], () => { clearTimeout(t); t = setTimeout(() => load(), 300) })
onMounted(() => load())
</script>
<template>
  <h1>Inventario</h1>
  <div class="inline">
    <label class="field">Buscar<input v-model="search" type="search" /></label>
    <label class="field">Categoría<select v-model="category"><option value="">Todas</option><option v-for="[v, l] in CATS" :key="v" :value="v">{{ l }}</option></select></label>
  </div>
  <details v-if="canEdit" class="item"><summary>Añadir material</summary><InventoryForm @saved="load()" /></details>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="loading && !items.length" class="muted">Cargando…</p>
  <p v-else-if="!items.length && !error" class="muted">No hay material con ese filtro.</p>
  <article v-for="it in items" :key="it.id" class="item" :class="{ late: ['needs_repair', 'in_repair'].includes(it.condition), ok: it.condition === 'retired' }">
    <strong>{{ it.name }}<template v-if="it.code"> · {{ it.code }}</template></strong>
    <span class="muted">{{ [it.category_label, it.brand, it.location].filter(Boolean).join(' · ') }}</span>
    <span>{{ it.available_quantity }} disponibles de {{ it.quantity }}<template v-if="it.on_loan_quantity"> ({{ it.on_loan_quantity }} prestadas)</template></span>
    <select v-if="canEdit" :value="it.condition" :aria-label="`Estado de ${it.name}`" @change="setCondition(it, ($event.target as HTMLSelectElement).value)">
      <option v-for="[v, l] in CONDS" :key="v" :value="v">{{ l }}</option>
    </select>
    <span v-else class="muted">{{ it.condition_label }}</span>
    <details v-if="canEdit"><summary>Editar datos</summary><InventoryForm :item="it" @saved="load()" /></details>
  </article>
  <button v-if="next" class="btn" :disabled="loading" @click="load(relPath(next!), true)">Ver más</button>
</template>
