<script setup lang="ts">
import { ref } from 'vue'
import { api, ApiError } from '@/api/http'

const email = ref(''), msg = ref(''), error = ref(''), busy = ref(false)
async function submit() {
  error.value = msg.value = ''; busy.value = true
  try {
    msg.value = (await api<{ detail: string }>('/auth/password-reset/', { method: 'POST', json: { email: email.value.trim() }, auth: false })).detail
  } catch (e) { error.value = e instanceof ApiError ? (e.status === 429 ? 'Demasiados intentos. Prueba más tarde.' : e.detail) : 'Sin conexión con el servidor.' }
  finally { busy.value = false }
}
</script>
<template>
  <section class="card">
    <h1>Recuperar contraseña</h1>
    <p class="muted">Te enviaremos un enlace al email de tu cuenta.</p>
    <form @submit.prevent="submit">
      <label class="field">Email<input v-model="email" type="email" autocomplete="username" required /></label>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <p v-if="msg" role="status">{{ msg }}</p>
      <button class="btn" :disabled="busy">Enviar enlace</button>
    </form>
    <p><RouterLink to="/login">Volver a entrar</RouterLink></p>
  </section>
</template>
<style scoped>.card { margin-top: 12vh; background: #fff; border: 1px solid var(--line); border-radius: var(--radius); padding: 1.75rem; }</style>
