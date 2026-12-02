<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { api, ApiError, relPath } from '@/api/http'
import type { Paginated, Piece, ScoreVersion } from '@/api/types'

const pieces = ref<Piece[]>([]), next = ref<string | null>(null), search = ref('')
const loading = ref(true), error = ref(''), busyId = ref<number | null>(null)

async function load(path = `/scores/pieces/?in_repertoire=true&search=${encodeURIComponent(search.value)}`, append = false) {
  loading.value = true; error.value = ''
  try {
    const page = await api<Paginated<Piece>>(path)
    pieces.value = append ? [...pieces.value, ...page.results] : page.results
    next.value = page.next
  } catch (e) { error.value = e instanceof ApiError ? e.detail : 'No se pudieron cargar las partituras.' }
  finally { loading.value = false }
}

// Los archivos solo se sirven con autenticación: se piden con el token y se guardan desde memoria.
async function download(v: ScoreVersion) {
  busyId.value = v.id; error.value = ''
  try {
    const blob = await api<Blob>(`/scores/versions/${v.id}/download/`, { blob: true })
    const url = URL.createObjectURL(blob), a = document.createElement('a')
    a.href = url; a.download = v.original_filename; a.click()
    setTimeout(() => URL.revokeObjectURL(url), 10_000)
  } catch (e) { error.value = e instanceof ApiError ? e.detail : 'No se pudo descargar el archivo.' }
  finally { busyId.value = null }
}

let t: ReturnType<typeof setTimeout>
watch(search, () => { clearTimeout(t); t = setTimeout(() => load(), 300) })
onMounted(() => load())
</script>
<template>
  <h1>Partituras</h1>
  <p class="muted">Aquí ves la versión vigente de las partes de tus secciones.</p>
  <label class="field">Buscar obra o compositor<input v-model="search" type="search" /></label>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="loading && !pieces.length" class="muted">Cargando…</p>
  <p v-else-if="!pieces.length && !error" class="muted">No hay obras con partituras disponibles para ti.</p>
  <article v-for="p in pieces" :key="p.id" class="piece">
    <h2>{{ p.title }}</h2>
    <p class="muted">{{ [p.composer, p.ensemble_label].filter(Boolean).join(' · ') }}</p>
    <p v-if="!p.current_versions.length" class="muted">Sin partes vigentes para tus secciones.</p>
    <button v-for="v in p.current_versions" :key="v.id" class="btn dl" :disabled="busyId === v.id" @click="download(v)">
      {{ busyId === v.id ? 'Descargando…' : `Descargar ${v.section_name ?? 'partitura general'} (v${v.version_number})` }}
    </button>
  </article>
  <button v-if="next" class="btn" :disabled="loading" @click="load(relPath(next!), true)">Ver más obras</button>
</template>
<style scoped>
.piece { background: #fff; border: 1px solid var(--line); border-radius: var(--radius); padding: 1rem; margin-bottom: .75rem; } .piece h2 { margin: 0; } .piece p { margin: .2rem 0 .6rem; }
.dl { margin: 0 .5rem .5rem 0; }
</style>
