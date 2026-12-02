<script setup lang="ts">
import { reactive, ref } from 'vue'
import { api, ApiError } from '@/api/http'

const props = defineProps<{ piece?: Record<string, any> }>()
const emit = defineEmits<{ saved: [] }>()
const p = props.piece
const f = reactive({
  title: p?.title ?? '', composer: p?.composer ?? '', ensemble: p?.ensemble ?? 'orchestra',
  in_repertoire: p?.in_repertoire ?? true, is_public_domain: p?.is_public_domain ?? false,
  rights_notes: p?.rights_notes ?? '', notes: p?.notes ?? '',
})
const error = ref(''), busy = ref(false), done = ref(false)
async function save() {
  busy.value = true; error.value = ''; done.value = false
  try {
    await api(p ? `/scores/pieces/${p.id}/` : '/scores/pieces/', { method: p ? 'PATCH' : 'POST', json: { ...f } })
    done.value = true; emit('saved')
    if (!p) Object.assign(f, { title: '', composer: '', rights_notes: '', notes: '' })
  } catch (e) { error.value = e instanceof ApiError ? e.detail : 'Sin conexión con el servidor.' }
  finally { busy.value = false }
}
</script>
<template>
  <form class="inline" @submit.prevent="save">
    <label class="field">Título<input v-model="f.title" required maxlength="200" /></label>
    <label class="field">Compositor/a<input v-model="f.composer" maxlength="200" /></label>
    <label class="field">Conjunto<select v-model="f.ensemble"><option value="orchestra">Orquesta</option><option value="choir">Coro</option><option value="both">Orquesta y coro</option></select></label>
    <label class="field"><span><input v-model="f.in_repertoire" type="checkbox" /> En el repertorio actual</span></label>
    <label class="field"><span><input v-model="f.is_public_domain" type="checkbox" /> Dominio público</span></label>
    <label class="field">Derechos de autor<input v-model="f.rights_notes" /></label>
    <label class="field">Notas<input v-model="f.notes" /></label>
    <button class="btn small" :disabled="busy">{{ piece ? 'Guardar cambios' : 'Añadir obra' }}</button>
    <span v-if="error" class="error" role="alert">{{ error }}</span><span v-else-if="done" class="ok-msg" role="status">Guardado.</span>
  </form>
</template>
