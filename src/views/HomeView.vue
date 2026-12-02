<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { api, ApiError } from '@/api/http'
import type { Paginated, Rehearsal } from '@/api/types'
import { useAuth } from '@/stores/auth'

const auth = useAuth()
const rehearsals = ref<Rehearsal[]>([]), loading = ref(true), error = ref('')
const TZ = 'Atlantic/Canary'
const day = (iso: string) => new Intl.DateTimeFormat('es-ES', { weekday: 'long', day: 'numeric', month: 'long', timeZone: TZ }).format(new Date(iso))
const hour = (iso: string) => new Intl.DateTimeFormat('es-ES', { hour: '2-digit', minute: '2-digit', timeZone: TZ }).format(new Date(iso))

onMounted(async () => {
  try {
    rehearsals.value = (await api<Paginated<Rehearsal>>('/rehearsals/rehearsals/?upcoming=true')).results
  } catch (e) { error.value = e instanceof ApiError ? e.detail : 'No se pudieron cargar los ensayos.' }
  finally { loading.value = false }
})
</script>

<template>
  <h1>Hola, {{ auth.user?.first_name }}</h1>
  <p class="muted">{{ auth.user?.memberships.map(m => m.section_name ?? m.area_name ?? m.role_label).join(' · ') }}</p>

  <h2>Próximos ensayos</h2>
  <p v-if="loading" class="muted">Cargando…</p>
  <p v-else-if="error" class="error" role="alert">{{ error }}</p>
  <p v-else-if="!rehearsals.length" class="muted">No hay ensayos programados todavía.</p>
  <ul v-else class="list">
    <li v-for="r in rehearsals" :key="r.id" :class="{ off: r.status === 'cancelled' }">
      <div class="when"><strong>{{ day(r.starts_at) }}</strong><span>{{ hour(r.starts_at) }}–{{ hour(r.ends_at) }}</span></div>
      <div>{{ r.kind_label }} en {{ r.venue_name }}<em v-if="r.status === 'cancelled'"> · {{ r.status_label }}</em></div>
      <p v-if="r.notes" class="muted">{{ r.notes }}</p>
    </li>
  </ul>
</template>

<style scoped>
.list { list-style: none; padding: 0; display: grid; gap: .75rem; }
li { background: #fff; border: 1px solid var(--line); border-left: 4px solid var(--brass); border-radius: var(--radius); padding: .9rem 1rem; }
li.off { border-left-color: var(--danger); opacity: .7; }
.when { display: flex; justify-content: space-between; text-transform: capitalize; }
.when span { text-transform: none; color: var(--slate-dark); }
p { margin: .3rem 0 0; }
</style>
