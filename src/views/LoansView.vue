<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, ApiError } from '@/api/http'
import type { Loan } from '@/api/types'

const loans = ref<Loan[]>([]), loading = ref(true), error = ref('')
const date = (s: string) => new Intl.DateTimeFormat('es-ES', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' }).format(new Date(s))
onMounted(async () => {
  try { loans.value = await api<Loan[]>('/inventory/loans/mine/') }
  catch (e) { error.value = e instanceof ApiError ? e.detail : 'No se pudieron cargar tus préstamos.' }
  finally { loading.value = false }
})
</script>
<template>
  <h1>Mis préstamos</h1>
  <p v-if="loading" class="muted">Cargando…</p>
  <p v-else-if="error" class="error" role="alert">{{ error }}</p>
  <p v-else-if="!loans.length" class="muted">No tienes material prestado.</p>
  <ul v-else class="list">
    <li v-for="l in loans" :key="l.id" :class="{ late: l.is_overdue, done: l.returned_at }">
      <strong>{{ l.item_name }}<template v-if="l.quantity > 1"> ×{{ l.quantity }}</template></strong>
      <span v-if="l.returned_at" class="muted">Devuelto el {{ date(l.returned_at) }}</span>
      <span v-else>{{ l.is_overdue ? 'Debías devolverlo el' : 'Devolver antes del' }} {{ date(l.due_date) }}</span>
      <span v-if="l.notes" class="muted">{{ l.notes }}</span>
    </li>
  </ul>
</template>
<style scoped>
.list { list-style: none; padding: 0; display: grid; gap: .6rem; }
li { background: #fff; border: 1px solid var(--line); border-left: 4px solid var(--brass); border-radius: var(--radius); padding: .8rem 1rem; display: grid; gap: .1rem; }
li.late { border-left-color: var(--danger); } li.late span:not(.muted) { color: var(--danger); } li.done { opacity: .65; border-left-color: var(--slate); }
</style>
