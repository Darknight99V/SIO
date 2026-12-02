<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { api, ApiError } from '@/api/http'
import type { AdminLoan, InventoryItem, Paginated, UserLite } from '@/api/types'

const loans = ref<AdminLoan[]>([]), items = ref<InventoryItem[]>([]), loading = ref(true), error = ref(''), msg = ref('')
const date = (s: string) => new Intl.DateTimeFormat('es-ES', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }).format(new Date(s))
const f = reactive({ item: 0, quantity: 1, due_date: '', borrower: 0, q: '' })
const found = ref<UserLite[]>([]), noSearch = ref(false)
const cond = reactive<Record<number, string>>({})

async function load() {
  try {
    loans.value = (await api<Paginated<AdminLoan>>('/inventory/loans/?active=true')).results
    items.value = (await api<Paginated<InventoryItem>>('/inventory/items/?available=true')).results
  } catch (e) { error.value = e instanceof ApiError ? e.detail : 'No se pudieron cargar los préstamos.' }
  finally { loading.value = false }
}
async function searchUser() {
  if (f.q.length < 2) return
  try { found.value = (await api<Paginated<UserLite>>(`/users/?is_active=true&search=${encodeURIComponent(f.q)}`)).results }
  catch (e) { if (e instanceof ApiError && e.status === 403) noSearch.value = true }
}
async function create() {
  error.value = msg.value = ''
  try {
    await api('/inventory/loans/', { method: 'POST', json: { item: f.item, borrower: f.borrower, quantity: f.quantity, due_date: f.due_date } })
    msg.value = 'Préstamo registrado.'; await load()
  } catch (e) { error.value = e instanceof ApiError ? e.detail : 'No se pudo registrar.' }
}
async function giveBack(l: AdminLoan) {
  error.value = msg.value = ''
  try { await api(`/inventory/loans/${l.id}/return/`, { method: 'POST', json: { condition_on_return: cond[l.id] ?? '' } }); msg.value = 'Devolución registrada.'; await load() }
  catch (e) { error.value = e instanceof ApiError ? e.detail : 'No se pudo registrar la devolución.' }
}
onMounted(load)
</script>
<template>
  <h1>Préstamos</h1>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="msg" class="ok-msg" role="status">{{ msg }}</p>
  <form class="item" @submit.prevent="create">
    <h2>Nuevo préstamo</h2>
    <div class="inline">
      <label class="field">Material<select v-model.number="f.item" required><option :value="0" disabled>Elige…</option><option v-for="i in items" :key="i.id" :value="i.id">{{ i.name }} ({{ i.available_quantity }})</option></select></label>
      <label class="field">Unidades<input v-model.number="f.quantity" type="number" min="1" required /></label>
      <label class="field">Devolver antes del<input v-model="f.due_date" type="date" required /></label>
    </div>
    <div v-if="!noSearch" class="inline">
      <label class="field">Persona<input v-model="f.q" type="search" placeholder="Nombre o email" @input="searchUser" /></label>
      <label class="field">Resultado<select v-model.number="f.borrower" required><option :value="0" disabled>Elige…</option><option v-for="u in found" :key="u.id" :value="u.id">{{ u.full_name }} · {{ u.email }}</option></select></label>
    </div>
    <label v-else class="field">Nº de usuario<input v-model.number="f.borrower" type="number" min="1" required /></label>
    <button class="btn small" :disabled="!f.item || !f.borrower">Registrar préstamo</button>
  </form>
  <h2>Pendientes de devolver</h2>
  <p v-if="loading" class="muted">Cargando…</p>
  <p v-else-if="!loans.length" class="muted">No hay préstamos activos.</p>
  <article v-for="l in loans" :key="l.id" class="item" :class="{ late: l.is_overdue }">
    <strong>{{ l.item_name }}<template v-if="l.quantity > 1"> ×{{ l.quantity }}</template> → {{ l.borrower_name }}</strong>
    <span :class="l.is_overdue ? 'error' : 'muted'">{{ l.is_overdue ? 'Vencido el' : 'Hasta el' }} {{ date(l.due_date) }}</span>
    <div class="inline"><select v-model="cond[l.id]" :aria-label="`Estado al devolver ${l.item_name}`"><option value="">Estado al devolver (sin cambios)</option><option value="good">Bueno</option><option value="fair">Aceptable</option><option value="needs_repair">Necesita reparación</option></select>
    <button class="btn small" @click="giveBack(l)">Registrar devolución</button></div>
  </article>
</template>
