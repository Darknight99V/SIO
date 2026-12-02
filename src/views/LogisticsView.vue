<script setup lang="ts">
import { computed, reactive, ref, watchEffect } from 'vue'
import { api, ApiError } from '@/api/http'
import type { ChecklistItem, Week, WeekEntry } from '@/api/types'
import { useAuth } from '@/stores/auth'

const TZ = 'Atlantic/Canary'
const auth = useAuth()
const tasks = reactive<Record<number, { title: string; area: number; due: string }>>({})
const areas = computed(() => auth.org?.departments.flatMap(d => d.areas.map(a => ({ ...a, dept: d.name }))) ?? [])
const day = ref(new Date()), week = ref<Week | null>(null), loading = ref(true), error = ref('')
const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
const shift = (n: number) => { const d = new Date(day.value); d.setDate(d.getDate() + n * 7); day.value = d }
const fmt = (s: string, o: Intl.DateTimeFormatOptions) => new Intl.DateTimeFormat('es-ES', { timeZone: TZ, ...o }).format(new Date(s))
const range = computed(() => week.value ? `${fmt(week.value.week_start, { day: 'numeric', month: 'long', timeZone: 'UTC' })} – ${fmt(week.value.week_end, { day: 'numeric', month: 'long', timeZone: 'UTC' })}` : '')

async function load() {
  loading.value = true; error.value = ''
  try {
    week.value = await api<Week>(`/logistics/weekly/?date=${iso(day.value)}`)
    for (const e of week.value.rehearsals) tasks[e.rehearsal.id] ??= { title: '', area: 0, due: '' }
  }
  catch (e) { error.value = e instanceof ApiError ? e.detail : 'No se pudo cargar la semana.' }
  finally { loading.value = false }
}
watchEffect(load)

async function setStatus(e: WeekEntry, it: ChecklistItem, status: string) {
  error.value = ''
  try { Object.assign(it, await api<ChecklistItem>(`/logistics/items/${it.id}/`, { method: 'PATCH', json: { status } })) ; await load() }
  catch (err) { error.value = err instanceof ApiError ? err.detail : 'No se pudo actualizar.'; await load() }
}
async function assign(it: ChecklistItem, who: number | null) {
  error.value = ''
  try { await api(`/logistics/items/${it.id}/`, { method: 'PATCH', json: { assignee: who } }) }
  catch (err) { error.value = err instanceof ApiError ? err.detail : 'No se pudo asignar.' }
  await load()
}
async function addTask(e: WeekEntry) {
  const t = tasks[e.rehearsal.id]; error.value = ''
  try {
    await api('/logistics/items/', { method: 'POST', json: { rehearsal: e.rehearsal.id, area: t.area, title: t.title, due_at: new Date(t.due).toISOString() } })
    tasks[e.rehearsal.id] = { title: '', area: 0, due: '' }; await load()
  } catch (err) { error.value = err instanceof ApiError ? err.detail : 'No se pudo añadir la tarea.' }
}
async function generate(e: WeekEntry) {
  error.value = ''
  try { await api(`/logistics/rehearsals/${e.rehearsal.id}/generate/`, { method: 'POST' }); await load() }
  catch (err) { error.value = err instanceof ApiError ? err.detail : 'No se pudo generar la lista.' }
}
</script>
<template>
  <div class="head"><button class="btn" aria-label="Semana anterior" @click="shift(-1)">‹</button><h1>{{ range || 'Logística' }}</h1><button class="btn" aria-label="Semana siguiente" @click="shift(1)">›</button></div>
  <p v-if="week?.summary.percentage_complete != null" class="muted">{{ week.summary.checklists_complete }} de {{ week.summary.rehearsals }} listas completas ({{ week.summary.percentage_complete }} %)</p>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="loading && !week" class="muted">Cargando…</p>
  <p v-else-if="week && !week.rehearsals.length" class="muted">No hay ensayos esta semana.</p>
  <section v-for="e in week?.rehearsals" :key="e.rehearsal.id" class="item" :class="{ ok: e.progress.is_complete }">
    <h2>{{ e.rehearsal.kind_label }} · {{ e.rehearsal.venue }}</h2>
    <span class="muted">{{ fmt(e.rehearsal.starts_at, { weekday: 'long', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' }) }}</span>
    <p>{{ e.attendance.sections_confirmed }}/{{ e.attendance.sections_expected }} secciones confirmadas · {{ e.attendance.total_expected }} músicos<template v-if="e.attendance.from_tenerife || e.attendance.from_la_palma"> · {{ e.attendance.from_tenerife }} desde Tenerife, {{ e.attendance.from_la_palma }} desde La Palma</template></p>
    <button v-if="!e.progress.has_checklist" class="btn small" @click="generate(e)">Generar lista de tareas</button>
    <template v-else>
      <p class="muted">{{ e.progress.resolved }}/{{ e.progress.total }} resueltas<template v-if="e.progress.overdue"> · {{ e.progress.overdue }} fuera de plazo</template><template v-if="e.progress.unassigned"> · {{ e.progress.unassigned }} sin asignar</template></p>
      <div v-for="it in e.checklist" :key="it.id" class="row" :class="{ late: it.is_overdue }">
        <div><strong>{{ it.title }}<template v-if="it.quantity != null"> ({{ it.quantity }})</template></strong>
          <div class="muted">{{ it.area_name }} · {{ it.assignee_name ?? 'Sin asignar' }} · {{ fmt(it.due_at, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) }}</div></div>
        <div class="inline"><button class="btn small" @click="assign(it, it.assignee === auth.user!.id ? null : auth.user!.id)">{{ it.assignee === auth.user!.id ? 'Quitarme' : 'Asignarme' }}</button>
        <select :value="it.status" :aria-label="`Estado de ${it.title}`" @change="setStatus(e, it, ($event.target as HTMLSelectElement).value)">
          <option value="pending">Pendiente</option><option value="done">Hecho</option><option value="not_needed">No necesario</option>
        </select></div>
      </div>
      <details v-if="tasks[e.rehearsal.id]"><summary>Añadir otra tarea</summary>
        <form class="inline" @submit.prevent="addTask(e)">
          <label class="field">Tarea<input v-model="tasks[e.rehearsal.id].title" required maxlength="150" /></label>
          <label class="field">Área<select v-model.number="tasks[e.rehearsal.id].area" required><option :value="0" disabled>Elige…</option><option v-for="a in areas" :key="a.id" :value="a.id">{{ a.dept }} / {{ a.name }}</option></select></label>
          <label class="field">Plazo<input v-model="tasks[e.rehearsal.id].due" type="datetime-local" required /></label>
          <button class="btn small">Añadir</button>
        </form></details>
      <button class="btn small" @click="generate(e)">Actualizar cantidades</button>
    </template>
  </section>
</template>
<style scoped>
.head { display: flex; align-items: center; justify-content: space-between; gap: .5rem; } .head h1 { margin: 0; font-size: 1.3rem; text-align: center; }
.row { display: flex; justify-content: space-between; gap: .75rem; align-items: center; border-top: 1px solid var(--line); padding: .5rem 0; } .row.late strong { color: var(--danger); }
.item h2 { margin: 0; }
</style>
