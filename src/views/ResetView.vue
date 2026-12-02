<script setup lang="ts">
import { ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api, ApiError } from '@/api/http'

const route = useRoute(), router = useRouter()
const uid = String(route.query.uid ?? ''), token = String(route.query.token ?? '')
const pass = ref(''), pass2 = ref(''), error = ref(''), busy = ref(false)

async function submit() {
  error.value = ''
  if (pass.value !== pass2.value) { error.value = 'Las contraseñas no coinciden.'; return }
  busy.value = true
  try {
    await api('/auth/password-reset/confirm/', { method: 'POST', auth: false, json: { uid, token, new_password: pass.value } })
    router.push({ name: 'login', query: { creada: '1' } })
  } catch (e) { error.value = e instanceof ApiError ? e.detail : 'Sin conexión con el servidor.' }
  finally { busy.value = false }
}
</script>
<template>
  <section class="card">
    <h1>Crea tu contraseña</h1>
    <p v-if="!uid || !token" class="error">Este enlace no es válido. <RouterLink to="/olvide-contrasena">Pide uno nuevo</RouterLink>.</p>
    <form v-else @submit.prevent="submit">
      <label class="field">Contraseña nueva<input v-model="pass" type="password" autocomplete="new-password" required /></label>
      <label class="field">Repite la contraseña<input v-model="pass2" type="password" autocomplete="new-password" required /></label>
      <p v-if="error" class="error" role="alert">{{ error }}</p>
      <button class="btn" :disabled="busy">Guardar contraseña</button>
    </form>
  </section>
</template>
<style scoped>.card { margin-top: 12vh; background: #fff; border: 1px solid var(--line); border-radius: var(--radius); padding: 1.75rem; }</style>
