<script setup lang="ts">
import { reactive, ref } from 'vue'
import { api, ApiError } from '@/api/http'

const props = defineProps<{ item?: Record<string, any> }>()
const emit = defineEmits<{ saved: [] }>()
const f = reactive({
  name: props.item?.name ?? '', category: props.item?.category ?? 'instrument', code: props.item?.code ?? '',
  brand: props.item?.brand ?? '', serial_number: props.item?.serial_number ?? '', quantity: props.item?.quantity ?? 1,
  location: props.item?.location ?? '', notes: props.item?.notes ?? '',
})
const error = ref(''), busy = ref(false), done = ref(false)
async function save() {
  busy.value = true; error.value = ''; done.value = false
  try {
    await api(props.item ? `/inventory/items/${props.item.id}/` : '/inventory/items/', { method: props.item ? 'PATCH' : 'POST', json: { ...f } })
    done.value = true; emit('saved')
    if (!props.item) Object.assign(f, { name: '', code: '', brand: '', serial_number: '', quantity: 1, location: '', notes: '' })
  } catch (e) { error.value = e instanceof ApiError ? e.detail : 'Sin conexión con el servidor.' }
  finally { busy.value = false }
}
</script>
<template>
  <form class="inline" @submit.prevent="save">
    <label class="field">Nombre<input v-model="f.name" required maxlength="120" /></label>
    <label class="field">Categoría<select v-model="f.category"><option value="instrument">Instrumento</option><option value="music_stand">Atril</option><option value="percussion">Percusión</option><option value="instrument_support">Soporte de instrumento</option><option value="acoustic_screen">Pantalla acústica</option><option value="other">Otro</option></select></label>
    <label class="field">Código<input v-model="f.code" maxlength="40" /></label>
    <label class="field">Marca/modelo<input v-model="f.brand" /></label>
    <label class="field">Nº de serie<input v-model="f.serial_number" /></label>
    <label class="field">Unidades<input v-model.number="f.quantity" type="number" min="1" required /></label>
    <label class="field">Ubicación<input v-model="f.location" /></label>
    <label class="field">Notas<input v-model="f.notes" /></label>
    <button class="btn small" :disabled="busy">{{ item ? 'Guardar cambios' : 'Añadir' }}</button>
    <span v-if="error" class="error" role="alert">{{ error }}</span><span v-else-if="done" class="ok-msg" role="status">Guardado.</span>
  </form>
</template>
