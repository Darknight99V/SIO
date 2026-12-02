import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { api, tokens } from '@/api/http'
import type { Org, User } from '@/api/types'

export const useAuth = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const org = ref<Org | null>(null)

  const roles = computed(() => new Set(user.value?.memberships.map(m => m.role) ?? []))
  const hasRole = (...r: string[]) => r.some(x => roles.value.has(x))
  /** Responsabilidad más allá de ser músico de sección (ve logística y asistencia). */
  const isStaff = computed(() => !!user.value?.memberships.some(m => m.role !== 'section_member'))
  const sectionIds = computed(() => user.value?.memberships.filter(m => m.section).map(m => m.section!) ?? [])

  async function login(email: string, password: string) {
    const data = await api<{ access: string; refresh: string; user: User }>('/auth/login/', {
      method: 'POST', json: { email, password }, auth: false,
    })
    tokens.set(data.access, data.refresh)
    user.value = data.user
    org.value = await api<Org>('/organization/')
  }
  async function loadMe() {
    ;[user.value, org.value] = await Promise.all([api<User>('/auth/me/'), api<Org>('/organization/')])
  }
  async function logout() {
    const refresh = tokens.refresh
    if (refresh) await api('/auth/logout/', { method: 'POST', json: { refresh } }).catch(() => {})
    clear()
  }
  /** Trabaja en alguna de estas áreas (miembro/responsable del área o de su departamento) o es coordinadora. */
  function canWorkIn(...slugs: string[]) {
    if (hasRole('coordinator')) return true
    const depts = org.value?.departments ?? []
    return !!user.value?.memberships.some(m =>
      (m.area != null && ['area_member', 'area_head'].includes(m.role) &&
        depts.some(d => d.areas.some(a => a.id === m.area && slugs.includes(a.slug)))) ||
      (m.department != null && ['department_member', 'department_head'].includes(m.role) &&
        depts.find(d => d.id === m.department)?.areas.some(a => slugs.includes(a.slug))))
  }
  const LOAN = ['prestamo-de-instrumentos', 'inventario'], INV = ['inventario', 'mantenimiento']
  /** Qué secciones de la app ve esta persona (la API sigue siendo quien decide de verdad). */
  function can(need: string) {
    switch (need) {
      case 'attendance': return hasRole('section_head')
      case 'logistics': return isStaff.value
      case 'inventory': return canWorkIn(...INV, ...LOAN) || hasRole('director')
      case 'loans': return canWorkIn(...LOAN)
      case 'rehearsals': return canWorkIn('espacios-de-ensayos') || hasRole('director', 'choir_director')
      case 'archive': return canWorkIn('archivo')
      case 'users': return canWorkIn('ingreso-y-base-de-datos') || hasRole('director')
      default: return true
    }
  }
  const headSectionIds = computed(() => user.value?.memberships.filter(m => m.role === 'section_head' && m.section).map(m => m.section!) ?? [])
  function clear() { tokens.clear(); user.value = null; org.value = null }

  return { user, org, canWorkIn, can, headSectionIds, roles, hasRole, isStaff, sectionIds, login, loadMe, logout, clear }
})
