<script setup lang="ts">
import { useAuth } from '@/stores/auth'
const auth = useAuth()
</script>
<template>
  <h1>Organización</h1>
  <p class="muted">Departamentos, áreas y secciones de la orquesta y el coro.</p>
  <section v-for="d in auth.org?.departments" :key="d.id" class="item">
    <h2>{{ d.name }}</h2>
    <p>{{ d.areas.map(a => a.name).join(', ') || 'Sin áreas' }}</p>
  </section>
  <h2>Secciones</h2>
  <p><strong>Orquesta:</strong> {{ auth.org?.sections.filter(s => s.kind === 'orchestra').map(s => s.name).join(', ') }}</p>
  <p><strong>Coro:</strong> {{ auth.org?.sections.filter(s => s.kind === 'choir').map(s => s.name).join(', ') }}</p>
</template>
