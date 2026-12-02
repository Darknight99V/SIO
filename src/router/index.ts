import { createRouter, createWebHistory } from 'vue-router'
import { tokens } from '@/api/http'
import { useAuth } from '@/stores/auth'

const pub = { public: true }
const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: pub },
    { path: '/olvide-contrasena', name: 'forgot', component: () => import('@/views/ForgotView.vue'), meta: pub },
    // El enlace de los correos (invitación y recuperación) lo genera el backend con esta ruta.
    { path: '/restablecer-contrasena', name: 'reset', component: () => import('@/views/ResetView.vue'), meta: pub },
    { path: '/', name: 'home', component: () => import('@/views/HomeView.vue') },
    { path: '/calendario', name: 'calendar', component: () => import('@/views/CalendarView.vue') },
    { path: '/partituras', name: 'scores', component: () => import('@/views/ScoresView.vue') },
    { path: '/prestamos', name: 'loans', component: () => import('@/views/LoansView.vue') },
    { path: '/asistencia', name: 'attendance', component: () => import('@/views/AttendanceView.vue'), meta: { need: 'attendance' } },
    { path: '/logistica', name: 'logistics', component: () => import('@/views/LogisticsView.vue'), meta: { need: 'logistics' } },
    { path: '/inventario', name: 'inventory', component: () => import('@/views/InventoryView.vue'), meta: { need: 'inventory' } },
    { path: '/gestion-ensayos', name: 'rehearsal-admin', component: () => import('@/views/RehearsalAdminView.vue'), meta: { need: 'rehearsals' } },
    { path: '/gestion-partituras', name: 'score-admin', component: () => import('@/views/ScoresAdminView.vue'), meta: { need: 'archive' } },
    { path: '/usuarios', name: 'users', component: () => import('@/views/UsersView.vue'), meta: { need: 'users' } },
    { path: '/organizacion', name: 'org', component: () => import('@/views/OrgView.vue'), meta: { need: 'users' } },
    { path: '/gestion-prestamos', name: 'loan-admin', component: () => import('@/views/LoanAdminView.vue'), meta: { need: 'loans' } },
  ],
})

router.beforeEach(async to => {
  const auth = useAuth()
  if (!to.meta.public) {
    if (!tokens.access && !tokens.refresh) return { name: 'login', query: { next: to.fullPath } }
    if (!auth.user) {
      try { await auth.loadMe() } catch { auth.clear(); return { name: 'login' } }
    }
    if (to.meta.need && !auth.can(to.meta.need as string)) return { name: 'home' }
  } else if (to.name === 'login' && auth.user) return { name: 'home' }
})

export default router
