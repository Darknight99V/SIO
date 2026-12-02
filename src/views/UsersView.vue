<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { api, ApiError, relPath } from '@/api/http'
import type { Paginated, User } from '@/api/types'
import { useAuth } from '@/stores/auth'
import RolePicker from '@/components/RolePicker.vue'
import { rolePayload, scopeOf } from '@/roles'

const auth = useAuth()
const users = ref<User[]>([]), next = ref<string | null>(null), loading = ref(true), error = ref(''), msg = ref('')
const search = ref(''), active = ref('true'), open = ref<number | null>(null)
// Ver puede la dirección; gestionar, Talento humano y la coordinadora.
const canManage = computed(() => auth.canWorkIn('ingreso-y-base-de-datos'))
const canGlobal = computed(() => auth.hasRole('coordinator'))
const nu = reactive({ email: '', first_name: '', last_name: '', phone: '', instrument: '' })
const nuRole = ref({ role: '', scope: 0 }), addRole = ref({ role: '', scope: 0 })
const edit = reactive({ email: '', first_name: '', last_name: '', phone: '', instrument: '' })

const fail = (e: unknown, d = 'No se pudo completar la acción.') => { msg.value = ''; error.value = e instanceof ApiError ? e.detail : d }
async function load(path?: string, append = false) {
  loading.value = true; error.value = ''
  try {
    const p = await api<Paginated<User>>(path ?? `/users/?search=${encodeURIComponent(search.value)}${active.value ? `&is_active=${active.value}` : ''}`)
    users.value = append ? [...users.value, ...p.results] : p.results; next.value = p.next
  } catch (e) { fail(e, 'No se pudieron cargar los usuarios.') } finally { loading.value = false }
}
function replace(u: User) { const i = users.value.findIndex(x => x.id === u.id); if (i >= 0) users.value[i] = u }
async function refresh(id: number, ok: string) { replace(await api<User>(`/users/${id}/`)); msg.value = ok; error.value = '' }
function toggle(u: User) {
  open.value = open.value === u.id ? null : u.id
  Object.assign(edit, { email: u.email, first_name: u.first_name, last_name: u.last_name, phone: u.phone, instrument: u.instrument })
  addRole.value = { role: '', scope: 0 }
}
const run = async (fn: () => Promise<unknown>, ok: string, id: number) => { try { await fn(); await refresh(id, ok) } catch (e) { fail(e) } }

async function create() {
  const memberships = nuRole.value.role ? [rolePayload(nuRole.value.role, nuRole.value.scope)] : []
  try {
    await api('/users/', { method: 'POST', json: { ...nu, memberships } })
    msg.value = 'Alta creada. Se ha enviado la invitación por email.'; error.value = ''
    Object.assign(nu, { email: '', first_name: '', last_name: '', phone: '', instrument: '' }); nuRole.value = { role: '', scope: 0 }
    await load()
  } catch (e) { fail(e, 'No se pudo crear la persona.') }
}
const saveData = (u: User) => run(() => api(`/users/${u.id}/`, { method: 'PATCH', json: { ...edit } }), 'Datos guardados.', u.id)
const deactivate = (u: User) => run(() => api(`/users/${u.id}/deactivate/`, { method: 'POST' }), 'Baja registrada.', u.id)
const reactivate = (u: User) => run(() => api(`/users/${u.id}/reactivate/`, { method: 'POST' }), 'Reingreso registrado.', u.id)
const invite = (u: User) => run(() => api(`/users/${u.id}/resend-invitation/`, { method: 'POST' }), 'Invitación reenviada.', u.id)
const endRole = (u: User, mid: number) => run(() => api(`/users/${u.id}/memberships/${mid}/`, { method: 'DELETE' }), 'Rol finalizado.', u.id)
const grant = (u: User) => run(() => api(`/users/${u.id}/memberships/`, { method: 'POST', json: rolePayload(addRole.value.role, addRole.value.scope) }), 'Rol asignado.', u.id)
const scopeLabel = (m: User['memberships'][number]) => m.section_name ?? m.area_name ?? m.department_name ?? 'Global'

let t: ReturnType<typeof setTimeout>
watch([search, active], () => { clearTimeout(t); t = setTimeout(() => load(), 300) })
onMounted(() => load())
</script>
<template>
  <h1>Usuarios</h1>
  <p v-if="error" class="error" role="alert">{{ error }}</p>
  <p v-if="msg" class="ok-msg" role="status">{{ msg }}</p>
  <details v-if="canManage" class="item"><summary>Dar de alta a una persona</summary>
    <form @submit.prevent="create">
      <div class="inline">
        <label class="field">Email<input v-model="nu.email" type="email" required /></label>
        <label class="field">Nombre<input v-model="nu.first_name" required /></label>
        <label class="field">Apellidos<input v-model="nu.last_name" required /></label>
        <label class="field">Teléfono<input v-model="nu.phone" type="tel" /></label>
        <label class="field">Instrumento<input v-model="nu.instrument" /></label>
      </div>
      <p class="muted">Rol inicial (opcional)</p>
      <RolePicker v-model="nuRole" :org="auth.org" :allow-global="canGlobal" />
      <button class="btn small">Crear y enviar invitación</button>
    </form>
  </details>
  <div class="inline">
    <label class="field">Buscar<input v-model="search" type="search" placeholder="Nombre o email" /></label>
    <label class="field">Estado<select v-model="active"><option value="true">Activos</option><option value="false">De baja</option><option value="">Todos</option></select></label>
  </div>
  <p v-if="loading && !users.length" class="muted">Cargando…</p>
  <p v-else-if="!users.length && !error" class="muted">No hay personas con ese filtro.</p>
  <article v-for="u in users" :key="u.id" class="item" :class="{ ok: !u.is_active }">
    <button class="btn small" :aria-expanded="open === u.id" @click="toggle(u)">{{ u.full_name || u.email }}{{ u.is_active ? '' : ' (de baja)' }}</button>
    <span class="muted">{{ u.email }}{{ u.instrument ? ` · ${u.instrument}` : '' }}</span>
    <span class="muted">{{ u.memberships.map(m => `${m.role_label}: ${scopeLabel(m)}`).join(' · ') || 'Sin roles' }}</span>
    <div v-if="open === u.id">
      <h2>Roles activos</h2>
      <div v-for="m in u.memberships" :key="m.id" class="inline"><span>{{ m.role_label }} · {{ scopeLabel(m) }}</span>
        <button v-if="canManage" class="btn small" @click="endRole(u, m.id)">Finalizar</button></div>
      <template v-if="canManage">
        <RolePicker v-model="addRole" :org="auth.org" :allow-global="canGlobal" />
        <button class="btn small" :disabled="!addRole.role || (scopeOf(addRole.role) !== 'global' && !addRole.scope)" @click="grant(u)">Asignar rol</button>
        <h2>Datos</h2>
        <form class="inline" @submit.prevent="saveData(u)">
          <label class="field">Email<input v-model="edit.email" type="email" required /></label>
          <label class="field">Nombre<input v-model="edit.first_name" required /></label>
          <label class="field">Apellidos<input v-model="edit.last_name" required /></label>
          <label class="field">Teléfono<input v-model="edit.phone" type="tel" /></label>
          <label class="field">Instrumento<input v-model="edit.instrument" /></label>
          <button class="btn small">Guardar datos</button>
        </form>
        <div class="inline">
          <button class="btn small" @click="invite(u)">Reenviar invitación</button>
          <button v-if="u.is_active" class="btn small" @click="deactivate(u)">Dar de baja</button>
          <button v-else class="btn small" @click="reactivate(u)">Reingresar</button>
        </div>
      </template>
    </div>
  </article>
  <button v-if="next" class="btn" :disabled="loading" @click="load(relPath(next!), true)">Ver más</button>
</template>
