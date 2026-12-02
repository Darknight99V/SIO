<script setup lang="ts">
import { computed } from 'vue'
import { ROLES, scopeOf } from '@/roles'
import type { Org } from '@/api/types'

const props = defineProps<{ org: Org | null; allowGlobal: boolean }>()
const model = defineModel<{ role: string; scope: number }>({ required: true })
const roles = computed(() => ROLES.filter(r => props.allowGlobal || r[2] !== 'global'))
const kind = computed(() => scopeOf(model.value.role))
const options = computed(() => {
  const o = props.org; if (!o) return []
  if (kind.value === 'section') return o.sections.map(s => ({ id: s.id, label: `${s.name} (${s.kind === 'choir' ? 'coro' : 'orquesta'})` }))
  if (kind.value === 'area') return o.departments.flatMap(d => d.areas.map(a => ({ id: a.id, label: `${d.name} / ${a.name}` })))
  if (kind.value === 'department') return o.departments.map(d => ({ id: d.id, label: d.name }))
  return []
})
</script>
<template>
  <div class="inline">
    <label class="field">Rol<select v-model="model.role" @change="model.scope = 0"><option value="" disabled>Elige…</option><option v-for="r in roles" :key="r[0]" :value="r[0]">{{ r[1] }}</option></select></label>
    <label v-if="kind && kind !== 'global'" class="field">Ámbito<select v-model.number="model.scope" required><option :value="0" disabled>Elige…</option><option v-for="o in options" :key="o.id" :value="o.id">{{ o.label }}</option></select></label>
  </div>
</template>
