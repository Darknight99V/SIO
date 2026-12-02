<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { api, ApiError, relPath } from '@/api/http'
import type { Paginated, Rehearsal } from '@/api/types'
import { useAuth } from '@/stores/auth'

type Venue = { id: number; name: string; address: string; requires_material_transport: boolean; notes: string; is_active: boolean }
const auth = useAuth()
const rehearsals = ref<Rehearsal[]>([]), venues = ref<Venue[]>([]), error = ref(''), msg = ref(''), loading = ref(true)
const canVenues = computed(() => auth.canWorkIn('espacios-de-ensayos'))
const manager = computed(() => canVenues.value) // gestiona todos los tipos
const kinds = computed(() => [['orchestra', 'Orquesta'], ['choir', 'Coro'], ['joint', 'Conjunto (orquesta y coro)']].filter(([k]) =>
  manager.value || (k !== 'choir' && auth.hasRole('director')) || (k !== 'orchestra' && auth.hasRole('choir_director'))))
const TZ = 'Atlantic/Canary'
const when = (s: string) => new Intl.DateTimeFormat('es-ES', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: TZ }).format(new Date(s))
const toLocal = (s: string) => { const d = new Date(s); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 16) }
const fail = (e: unknown, d: string) => { msg.value = ''; error.value = e instanceof ApiError ? e.detail : d }

const blank = () => ({ id: 0, kind: '', venue: 0, starts: '', ends: '', notes: '' })
const rf = reactive(blank())
const vf = reactive({ id: 0, name: '', address: '', requires_material_transport: false, notes: '', is_active: true })

async function all<T>(path: string): Promise<T[]> {
  let page = await api<Paginated<T>>(path); const out = [...page.results]
  while (page.next) { page = await api<Paginated<T>>(relPath(page.next)); out.push(...page.results) }
  return out
}
async function load() {
  try {
    ;[rehearsals.value, venues.value] = await Promise.all([all<Rehearsal>('/rehearsals/rehearsals/?upcoming=true'), all<Venue>('/rehearsals/venues/')])
  } catch (e) { fail(e, 'No se pudieron cargar los datos.') } finally { loading.value = false }
}
function editR(r: Rehearsal) { Object.assign(rf, { id: r.id, kind: r.kind, venue: r.venue, starts: toLocal(r.starts_at), ends: toLocal(r.ends_at), notes: r.notes }) }
async function saveR() {
  const json = { kind: rf.kind, venue: rf.venue, starts_at: new Date(rf.starts).toISOString(), ends_at: new Date(rf.ends).toISOString(), notes: rf.notes }
  try {
    await api(rf.id ? `/rehearsals/rehearsals/${rf.id}/` : '/rehearsals/rehearsals/', { method: rf.id ? 'PATCH' : 'POST', json })
    msg.value = rf.id ? 'Ensayo actualizado.' : 'Ensayo creado.'; error.value = ''; Object.assign(rf, blank()); await load()
  } catch (e) { fail(e, 'No se pudo guardar el ensayo.') }
}
async function cancel(r: Rehearsal) {
  if (!confirm(`¿Cancelar el ensayo del ${when(r.starts_at)}?`)) return
  try { await api(`/rehearsals/rehearsals/${r.id}/cancel/`, { method: 'POST' }); msg.value = 'Ensayo cancelado.'; await load() }
  catch (e) { fail(e, 'No se pudo cancelar.') }
}
function editV(v: Venue) { Object.assign(vf, v) }
async function saveV() {
  const { id, ...json } = vf
  try {
    await api(id ? `/rehearsals/venues/${id}/` : '/rehearsals/venues/', { method: id ? 'PATCH' : 'POST', json })
    msg.value = 'Lugar guardado.'; error.value = ''; Object.assign(vf, { id: 0, name: '', address: '', requires_material_transport: false, notes: '', is_active: true }); await load()
  } catch (e) { fail(e, 'No se pudo guardar el lugar.') }
}
onMounted(load)
</script>
<template>
  <h1>Gestión de ensayos</h1>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="msg" class="ok-msg" role="status">{{ msg }}</p>
  <form class="item" @submit.prevent="saveR">
    <h2>{{ rf.id ? 'Editar ensayo' : 'Nuevo ensayo' }}</h2>
    <div class="inline">
      <label class="field">Tipo<select v-model="rf.kind" required><option value="" disabled>Elige…</option><option v-for="[v, l] in kinds" :key="v" :value="v">{{ l }}</option></select></label>
      <label class="field">Lugar<select v-model.number="rf.venue" required><option :value="0" disabled>Elige…</option><option v-for="v in venues.filter(x => x.is_active)" :key="v.id" :value="v.id">{{ v.name }}</option></select></label>
      <label class="field">Empieza<input v-model="rf.starts" type="datetime-local" required /></label>
      <label class="field">Termina<input v-model="rf.ends" type="datetime-local" required /></label>
      <label class="field">Notas<input v-model="rf.notes" /></label>
    </div>
    <div class="inline"><button class="btn small">{{ rf.id ? 'Guardar cambios' : 'Crear ensayo' }}</button>
      <button v-if="rf.id" type="button" class="btn small" @click="Object.assign(rf, blank())">Descartar</button></div>
  </form>
  <h2>Próximos ensayos</h2>
  <p v-if="loading" class="muted">Cargando…</p>
  <p v-else-if="!rehearsals.length" class="muted">No hay ensayos programados.</p>
  <article v-for="r in rehearsals" :key="r.id" class="item" :class="{ late: r.status === 'cancelled' }">
    <strong>{{ r.kind_label }} · {{ r.venue_name }}<em v-if="r.status === 'cancelled'"> (cancelado)</em></strong>
    <span class="muted">{{ when(r.starts_at) }} – {{ when(r.ends_at) }}</span>
    <div v-if="r.status === 'scheduled'" class="inline"><button class="btn small" @click="editR(r)">Editar</button><button class="btn small" @click="cancel(r)">Cancelar ensayo</button></div>
  </article>
  <template v-if="canVenues">
    <h2>Lugares de ensayo</h2>
    <form class="item" @submit.prevent="saveV">
      <div class="inline">
        <label class="field">Nombre<input v-model="vf.name" required maxlength="120" /></label>
        <label class="field">Dirección<input v-model="vf.address" /></label>
        <label class="field">Notas<input v-model="vf.notes" /></label>
        <label class="field"><span><input v-model="vf.requires_material_transport" type="checkbox" /> Hay que trasladar material</span></label>
        <label class="field"><span><input v-model="vf.is_active" type="checkbox" /> Activo</span></label>
      </div>
      <button class="btn small">{{ vf.id ? 'Guardar lugar' : 'Añadir lugar' }}</button>
    </form>
    <article v-for="v in venues" :key="v.id" class="item" :class="{ ok: !v.is_active }">
      <strong>{{ v.name }}{{ v.is_active ? '' : ' (desactivado)' }}</strong>
      <span class="muted">{{ [v.address, v.requires_material_transport ? 'requiere traslado de material' : ''].filter(Boolean).join(' · ') }}</span>
      <button class="btn small" @click="editV(v)">Editar</button>
    </article>
  </template>
</template>
