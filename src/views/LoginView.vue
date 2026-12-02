<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError } from '@/api/http'
import { useAuth } from '@/stores/auth'

const auth = useAuth(), router = useRouter(), route = useRoute()
const email = ref(''), password = ref(''), error = ref(''), busy = ref(false)

async function submit() {
  error.value = ''; busy.value = true
  try {
    await auth.login(email.value.trim(), password.value)
    router.push((route.query.next as string) || { name: 'home' })
  } catch (e) {
    error.value = e instanceof ApiError
      ? (e.status === 429 ? 'Demasiados intentos. Espera un minuto.' : e.status === 401 ? 'Email o contraseña incorrectos.' : e.detail)
      : 'Sin conexión con el servidor.'
  } finally { busy.value = false }
}
</script>

<template>
  <section class="login">
    <h1>La orquesta de todos y para todos</h1>
    <p class="muted">Accede con tu cuenta de la OCGC.</p>
    <form @submit.prevent="submit">
      <label class="field">Email<input v-model="email" type="email" autocomplete="username" required /></label>
      <label class="field">Contraseña<input v-model="password" type="password" autocomplete="current-password" required /></label>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button class="btn" :disabled="busy">{{ busy ? 'Entrando…' : 'Entrar' }}</button>
    </form>
    <p><RouterLink to="/olvide-contrasena">He olvidado mi contraseña</RouterLink></p>
  </section>
</template>

<style scoped>
.login { margin-top: 12vh; background: #fff; border: 1px solid var(--line); border-radius: var(--radius); padding: 1.75rem; }
</style>
