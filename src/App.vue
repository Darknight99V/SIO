<script setup lang="ts">
import { useRouter } from 'vue-router'
import { useAuth } from '@/stores/auth'

const auth = useAuth()
const router = useRouter()
async function exit() { await auth.logout(); router.push({ name: 'login' }) }
</script>

<template>
  <header v-if="auth.user" class="bar">
    <RouterLink to="/" class="brand">OCGC</RouterLink>
    <nav>
      <RouterLink to="/">Inicio</RouterLink>
      <RouterLink to="/calendario">Calendario</RouterLink>
      <RouterLink to="/partituras">Partituras</RouterLink>
      <RouterLink to="/prestamos">Mis préstamos</RouterLink>
      <RouterLink v-if="auth.can('attendance')" to="/asistencia">Asistencia</RouterLink>
      <RouterLink v-if="auth.can('logistics')" to="/logistica">Logística</RouterLink>
      <RouterLink v-if="auth.can('inventory')" to="/inventario">Inventario</RouterLink>
      <RouterLink v-if="auth.can('loans')" to="/gestion-prestamos">Préstamos</RouterLink>
      <RouterLink v-if="auth.can('rehearsals')" to="/gestion-ensayos">Ensayos</RouterLink>
      <RouterLink v-if="auth.can('archive')" to="/gestion-partituras">Archivo</RouterLink>
      <RouterLink v-if="auth.can('users')" to="/usuarios">Usuarios</RouterLink>
      <RouterLink v-if="auth.can('users')" to="/organizacion">Organización</RouterLink>
    </nav>
    <button class="btn ghost" @click="exit">Salir</button>
  </header>
  <main><RouterView /></main>
</template>

<style scoped>
.bar { display: flex; align-items: center; gap: 1.2rem; background: var(--slate); color: #fff; padding: .7rem 1rem; padding-top: calc(.7rem + env(safe-area-inset-top)); position: sticky; top: 0; z-index: 5; }
.brand { font-family: Georgia, serif; font-weight: 700; font-size: 1.25rem; color: #fff; text-decoration: none; }
nav { display: flex; flex-wrap: wrap; gap: .4rem 1rem; flex: 1; }
nav a { color: #fff; text-decoration: none; opacity: .85; }
nav a.router-link-exact-active { opacity: 1; border-bottom: 2px solid var(--brass); }
main { max-width: 46rem; margin: 0 auto; padding: 1.25rem 1rem 3rem; }
</style>
