<script setup lang="ts">
import { onMounted, reactive, ref, watch } from 'vue'
import { api, ApiError, relPath } from '@/api/http'
import type { Paginated, Piece, ScoreVersion } from '@/api/types'
import { useAuth } from '@/stores/auth'
import PieceForm from '@/components/PieceForm.vue'

type P = Piece & Record<string, any>
type V = ScoreVersion & { is_current: boolean; uploaded_at: string; size_bytes: number }
type Stats = { pieces_in_repertoire: number; with_current_version: number; percentage: number | null; missing: { id: number; title: string }[] }
const auth = useAuth()
const pieces = ref<P[]>([]), next = ref<string | null>(null), search = ref(''), stats = ref<Stats | null>(null)
const versions = reactive<Record<number, V[]>>({})
const up = reactive<Record<number, { section: number | null; kind: string; arranger: string; notes: string; make_current: boolean; file: File | null }>>({})
const loading = ref(true), error = ref(''), msg = ref('')
const mb = (b: number) => `${(b / 1048576).toFixed(1)} MB`
const fail = (e: unknown, d: string) => { msg.value = ''; error.value = e instanceof ApiError ? e.detail : d }

async function load(path?: string, append = false) {
  loading.value = true; error.value = ''
  try {
    const page = await api<Paginated<P>>(path ?? `/scores/pieces/?search=${encodeURIComponent(search.value)}`)
    pieces.value = append ? [...pieces.value, ...page.results] : page.results; next.value = page.next
    for (const p of page.results) up[p.id] ??= { section: null, kind: 'original', arranger: '', notes: '', make_current: true, file: null }
  } catch (e) { fail(e, 'No se pudo cargar el archivo.') } finally { loading.value = false }
}
const loadStats = async () => { try { stats.value = await api<Stats>('/scores/pieces/stats/') } catch { stats.value = null } }
async function loadVersions(id: number) {
  try { versions[id] = (await api<Paginated<V>>(`/scores/versions/?piece=${id}`)).results } catch (e) { fail(e, 'No se pudieron cargar las versiones.') }
}
async function upload(p: P) {
  const u = up[p.id]; if (!u.file) return
  const fd = new FormData()
  fd.append('piece', String(p.id)); fd.append('file', u.file); fd.append('kind', u.kind)
  fd.append('arranger', u.arranger); fd.append('notes', u.notes); fd.append('make_current', String(u.make_current))
  if (u.section) fd.append('section', String(u.section))
  try {
    await api('/scores/versions/', { method: 'POST', body: fd })
    msg.value = 'Versión subida.'; error.value = ''
    up[p.id] = { section: null, kind: 'original', arranger: '', notes: '', make_current: true, file: null }
    await Promise.all([load(), loadVersions(p.id), loadStats()])
  } catch (e) { fail(e, 'No se pudo subir el archivo.') }
}
async function makeCurrent(p: P, v: V) {
  try { await api(`/scores/versions/${v.id}/make-current/`, { method: 'POST' }); msg.value = 'Versión vigente actualizada.'; await Promise.all([loadVersions(p.id), load(), loadStats()]) }
  catch (e) { fail(e, 'No se pudo cambiar la versión vigente.') }
}
let t: ReturnType<typeof setTimeout>
watch(search, () => { clearTimeout(t); t = setTimeout(() => load(), 300) })
onMounted(() => { load(); loadStats() })
</script>
<template>
  <h1>Archivo de partituras</h1>
  <p v-if="stats" class="muted">{{ stats.with_current_version }} de {{ stats.pieces_in_repertoire }} obras del repertorio tienen versión vigente<template v-if="stats.percentage != null"> ({{ stats.percentage }} %)</template>.
    <template v-if="stats.missing.length"> Faltan: {{ stats.missing.map(m => m.title).join(', ') }}.</template></p>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="msg" class="ok-msg" role="status">{{ msg }}</p>
  <details class="item"><summary>Añadir obra</summary><PieceForm @saved="load(); loadStats()" /></details>
  <label class="field">Buscar obra o compositor<input v-model="search" type="search" /></label>
  <p v-if="loading && !pieces.length" class="muted">Cargando…</p>
  <article v-for="p in pieces" :key="p.id" class="item" :class="{ ok: p.in_repertoire === false }">
    <strong>{{ p.title }}</strong>
    <span class="muted">{{ [p.composer, p.ensemble_label, p.in_repertoire === false ? 'fuera del repertorio' : ''].filter(Boolean).join(' · ') }}</span>
    <span>{{ p.current_versions.length ? `Vigentes: ${p.current_versions.map(v => v.section_name ?? 'general').join(', ')}` : 'Sin versión vigente' }}</span>
    <details><summary>Editar datos</summary><PieceForm :piece="p" @saved="load(); loadStats()" /></details>
    <details v-if="up[p.id]"><summary>Subir versión</summary>
      <form class="inline" @submit.prevent="upload(p)">
        <label class="field">Archivo (PDF, MusicXML, MIDI o MP3)<input type="file" accept=".pdf,.mxl,.musicxml,.mid,.midi,.mp3" required @change="up[p.id].file = ($event.target as HTMLInputElement).files?.[0] ?? null" /></label>
        <label class="field">Sección<select v-model="up[p.id].section"><option :value="null">General (todas)</option><option v-for="s in auth.org?.sections" :key="s.id" :value="s.id">{{ s.name }}</option></select></label>
        <label class="field">Tipo<select v-model="up[p.id].kind"><option value="original">Original</option><option value="arrangement">Arreglo</option></select></label>
        <label class="field">Arreglista<input v-model="up[p.id].arranger" /></label>
        <label class="field">Notas<input v-model="up[p.id].notes" /></label>
        <label class="field"><span><input v-model="up[p.id].make_current" type="checkbox" /> Hacer vigente</span></label>
        <button class="btn small" :disabled="!up[p.id].file">Subir</button>
      </form>
    </details>
    <details @toggle="($event.target as HTMLDetailsElement).open && loadVersions(p.id)"><summary>Todas las versiones</summary>
      <p v-if="versions[p.id]?.length === 0" class="muted">Aún no hay versiones.</p>
      <div v-for="v in versions[p.id]" :key="v.id" class="inline">
        <span>{{ v.section_name ?? 'General' }} · v{{ v.version_number }} · {{ v.kind_label }} · {{ v.original_filename }} ({{ mb(v.size_bytes) }})</span>
        <strong v-if="v.is_current">Vigente</strong>
        <button v-else class="btn small" @click="makeCurrent(p, v)">Hacer vigente</button>
      </div>
    </details>
  </article>
  <button v-if="next" class="btn" :disabled="loading" @click="load(relPath(next!), true)">Ver más obras</button>
</template>
