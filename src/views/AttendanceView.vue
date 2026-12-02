<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { api, ApiError, relPath } from '@/api/http'
import type { Attendance, Paginated, Rehearsal } from '@/api/types'
import { useAuth } from '@/stores/auth'

type R = Rehearsal & { attendance: Attendance | null }
const auth = useAuth()
const list = ref<R[]>([]), loading = ref(true), error = ref('')
const form = reactive<Record<string, { n: number; t: number; l: number; busy: boolean; msg: string }>>({})
const TZ = 'Atlantic/Canary'
const when = (s: string) => new Intl.DateTimeFormat('es-ES', { weekday: 'long', day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit', timeZone: TZ }).format(new Date(s))
const key = (r: number, s: number) => `${r}-${s}`

const rows = computed(() => list.value.flatMap(r =>
  (r.attendance?.by_section ?? []).filter(s => auth.headSectionIds.includes(s.section)).map(s => ({ r, s }))))

onMounted(async () => {
  try {
    let page = await api<Paginated<R>>('/rehearsals/rehearsals/?upcoming=true&status=scheduled')
    const all = [...page.results]
    while (page.next) { page = await api<Paginated<R>>(relPath(page.next)); all.push(...page.results) }
    list.value = all
    for (const { r, s } of rows.value) form[key(r.id, s.section)] = { n: s.expected_count ?? 0, t: s.from_tenerife ?? 0, l: s.from_la_palma ?? 0, busy: false, msg: '' }
  } catch (e) { error.value = e instanceof ApiError ? e.detail : 'No se pudieron cargar los ensayos.' }
  finally { loading.value = false }
})

async function save(r: R, sectionId: number) {
  const f = form[key(r.id, sectionId)]; f.busy = true; f.msg = ''
  try {
    r.attendance = await api<Attendance>(`/rehearsals/rehearsals/${r.id}/attendance/${sectionId}/`, {
      method: 'PUT', json: { expected_count: f.n, from_tenerife: f.t, from_la_palma: f.l },
    })
    f.msg = 'Asistencia confirmada.'
  } catch (e) { f.msg = e instanceof ApiError ? e.detail : 'Sin conexión con el servidor.' }
  finally { f.busy = false }
}
</script>
<template>
  <h1>Asistencia de mi sección</h1>
  <p class="muted">Confirma cuántos músicos vienen a cada ensayo. Se puede corregir hasta que empiece.</p>
  <p v-if="loading" class="muted">Cargando…</p>
  <p v-else-if="error" class="error" role="alert">{{ error }}</p>
  <p v-else-if="!rows.length" class="muted">No hay ensayos próximos en los que tu sección deba confirmar.</p>
  <form v-for="{ r, s } in rows" :key="key(r.id, s.section)" class="item" :class="{ ok: s.confirmed }" @submit.prevent="save(r, s.section)">
    <strong>{{ s.section_name }} · {{ r.kind_label }}</strong>
    <span class="muted">{{ when(r.starts_at) }} · {{ r.venue_name }}</span>
    <div class="inline">
      <label class="field">Asistentes<input v-model.number="form[key(r.id, s.section)].n" type="number" min="0" max="500" required /></label>
      <label class="field">Desde Tenerife<input v-model.number="form[key(r.id, s.section)].t" type="number" min="0" /></label>
      <label class="field">Desde La Palma<input v-model.number="form[key(r.id, s.section)].l" type="number" min="0" /></label>
      <button class="btn small" :disabled="form[key(r.id, s.section)].busy">{{ s.confirmed ? 'Actualizar' : 'Confirmar' }}</button>
    </div>
    <p v-if="form[key(r.id, s.section)].msg" class="ok-msg" role="status">{{ form[key(r.id, s.section)].msg }}</p>
  </form>
</template>
