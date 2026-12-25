<script setup>
import { ref, computed } from 'vue'
import { GRUPOS } from './secciones'
import BaseInput from '@/components/ui/BaseInput.vue'
import BaseButton from '@/components/ui/BaseButton.vue'

// `resumenes[id]` = { texto, falta, cargando }: el valor guardado de cada sección.
const props = defineProps({
  activa: { type: String, default: '' },
  resumenes: { type: Object, required: true },
  sinGuardar: { type: Array, default: () => [] },
})

const busqueda = ref('')
const normalizar = t => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()

const grupos = computed(() => {
  const palabras = normalizar(busqueda.value).split(/\s+/).filter(Boolean)
  if (!palabras.length) return GRUPOS
  return GRUPOS
    .map(g => ({
      ...g,
      secciones: g.secciones.filter(s => {
        const texto = normalizar(`${g.titulo} ${s.titulo} ${s.descripcion} ${s.buscar}`)
        return palabras.every(p => texto.includes(p))
      }),
    }))
    .filter(g => g.secciones.length)
})
const cantidad = computed(() => grupos.value.reduce((n, g) => n + g.secciones.length, 0))
</script>

<template>
  <nav aria-label="Secciones de ajustes" class="lg:sticky lg:top-20 lg:self-start lg:max-h-[calc(100vh-6rem)] lg:overflow-y-auto lg:p-1 lg:-m-1">
    <BaseInput v-model="busqueda" type="search" placeholder="Buscar un ajuste" aria-label="Buscar un ajuste">
      <template #prefix><i class="fa-solid fa-magnifying-glass text-xs" aria-hidden="true"></i></template>
    </BaseInput>
    <p class="sr-only" role="status">{{ busqueda.trim() ? `${cantidad} secciones encontradas` : '' }}</p>

    <div v-if="!cantidad" class="px-3 py-6 text-sm text-slate-600 dark:text-slate-300">
      <p>Ningún ajuste coincide con “{{ busqueda.trim() }}”.</p>
      <BaseButton variant="secondary" size="sm" class="mt-3" @click="busqueda = ''">Ver todos</BaseButton>
    </div>

    <div v-for="g in grupos" :key="g.titulo" class="mt-5">
      <h2 class="px-3 mb-1 text-xs font-semibold font-sans tracking-normal text-slate-500 dark:text-slate-400">{{ g.titulo }}</h2>
      <ul>
        <li v-for="s in g.secciones" :key="s.id">
          <router-link
            :to="{ name: 'ajustes', query: { seccion: s.id } }"
            :aria-current="activa === s.id ? 'page' : undefined"
            class="flex items-center gap-3 px-3 py-2.5 lg:py-2 rounded-lg transition-colors"
            :class="activa === s.id
              ? 'lg:bg-brand-50 lg:dark:bg-brand-500/15'
              : 'hover:bg-slate-100 dark:hover:bg-slate-800'"
          >
            <span class="min-w-0 flex-1">
              <span
                class="block text-sm font-medium"
                :class="activa === s.id ? 'text-slate-900 dark:text-white lg:text-brand-700 lg:dark:text-brand-200' : 'text-slate-900 dark:text-white'"
              >{{ s.titulo }}</span>
              <span v-if="props.resumenes[s.id].cargando" class="skeleton block h-3 w-24 mt-1.5"></span>
              <span
                v-else
                class="block text-xs truncate"
                :class="props.resumenes[s.id].falta ? 'text-amber-700 dark:text-amber-400' : 'text-slate-500 dark:text-slate-400'"
              >
                <i v-if="props.resumenes[s.id].falta" class="fa-solid fa-triangle-exclamation mr-1" aria-hidden="true"></i>{{ props.resumenes[s.id].texto }}
              </span>
            </span>
            <span
              v-if="sinGuardar.includes(s.id)"
              class="shrink-0 text-xs font-medium text-brand-700 dark:text-brand-300"
            >Sin guardar</span>
            <i class="lg:hidden fa-solid fa-chevron-right text-xs text-slate-400" aria-hidden="true"></i>
          </router-link>
        </li>
      </ul>
    </div>

    <p class="mt-6 px-3 text-xs text-slate-500 dark:text-slate-400">
      El menú lateral se ordena desde la misma barra, con el lápiz que está al lado del nombre.
    </p>
  </nav>
</template>
