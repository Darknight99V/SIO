<script setup lang="ts">
import { computed, ref, watchEffect } from 'vue'
import { api, ApiError, relPath } from '@/api/http'
import type { Paginated, Rehearsal } from '@/api/types'

const TZ = 'Atlantic/Canary'
const cursor = ref(new Date()) // cualquier día del mes mostrado
const items = ref<Rehearsal[]>([]), loading = ref(true), error = ref('')

const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const title = computed(() => new Intl.DateTimeFormat('es-ES', { month: 'long', year: 'numeric' }).format(cursor.value))
const shift = (n: number) => { const d = new Date(cursor.value); d.setDate(1); d.setMonth(d.getMonth() + n); cursor.value = d }
const dayKey = (s: string) => new Intl.DateTimeFormat('en-CA', { timeZone: TZ }).format(new Date(s))
const dayLabel = (k: string) => new Intl.DateTimeFormat('es-ES', { weekday: 'long', day: 'numeric', timeZone: 'UTC' }).format(new Date(k))
const hour = (s: string) => new Intl.DateTimeFormat('es-ES', { hour: '2-digit', minute: '2-digit', timeZone: TZ }).format(new Date(s))

const days = computed(() => {
  const g = new Map<string, Rehearsal[]>()
  for (const r of items.value) (g.get(dayKey(r.starts_at)) ?? g.set(dayKey(r.starts_at), []).get(dayKey(r.starts_at))!).push(r)
  return [...g.entries()]
})

watchEffect(async () => {
  const y = cursor.value.getFullYear(), m = cursor.value.getMonth()
  const from = iso(new Date(y, m, 1)), to = iso(new Date(y, m + 1, 0))
  loading.value = true; error.value = ''
  try {
    let page = await api<Paginated<Rehearsal>>(`/rehearsals/rehearsals/?from=${from}&to=${to}`)
    const all = [...page.results]
    while (page.next) { page = await api<Paginated<Rehearsal>>(relPath(page.next)); all.push(...page.results) }
    items.value = all
  } catch (e) { error.value = e instanceof ApiError ? e.detail : 'No se pudo cargar el calendario.' }
  finally { loading.value = false }
})
</script>
<template>
  <div class="head">
    <button class="btn" aria-label="Mes anterior" @click="shift(-1)">‹</button>
    <h1>{{ title }}</h1>
    <button class="btn" aria-label="Mes siguiente" @click="shift(1)">›</button>
  </div>
  <p v-if="loading" class="muted">Cargando…</p>
  <p v-else-if="error" class="error" role="alert">{{ error }}</p>
  <p v-else-if="!days.length" class="muted">No hay ensayos este mes.</p>
  <section v-for="[k, list] in days" :key="k" class="day">
    <h2>{{ dayLabel(k) }}</h2>
    <div v-for="r in list" :key="r.id" class="row" :class="{ off: r.status === 'cancelled' }">
      <strong>{{ hour(r.starts_at) }}–{{ hour(r.ends_at) }}</strong>
      <span>{{ r.kind_label }} · {{ r.venue_name }}<em v-if="r.status === 'cancelled'"> (cancelado)</em></span>
      <p v-if="r.notes" class="muted">{{ r.notes }}</p>
    </div>
  </section>
</template>
<style scoped>
.head { display: flex; align-items: center; justify-content: space-between; } .head h1 { text-transform: capitalize; margin: 0; }
.day { margin-top: 1.25rem; } .day h2 { text-transform: capitalize; }
.row { background: #fff; border: 1px solid var(--line); border-left: 4px solid var(--brass); border-radius: var(--radius); padding: .7rem 1rem; margin-bottom: .5rem; display: grid; gap: .1rem; }
.row.off { border-left-color: var(--danger); opacity: .7; } p { margin: 0; }
</style>
