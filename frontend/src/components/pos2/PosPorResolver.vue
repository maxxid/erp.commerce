<script setup>
import { computed, ref } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'

const props = defineProps({
  pendientes: { type: Array, required: true },
  resolver: { type: Function, required: true },
})
const emit = defineEmits(['descartar'])

const actual = computed(() => props.pendientes.find(p => p.estado !== 'buscando') || props.pendientes[0])
const falta = ref(false)

function confirmar() {
  falta.value = !props.resolver(actual.value)
}
</script>

<template>
  <Transition name="aviso">
    <div v-if="actual" class="shrink-0 mx-3 md:mx-0 my-2 rounded-2xl border border-amber-400/30 bg-amber-500/[0.08] backdrop-blur-xl p-3 shadow-lg shadow-amber-950/20">
      <div class="flex items-center gap-2">
        <i :class="actual.estado === 'buscando' ? 'fa-solid fa-circle-notch fa-spin' : 'fa-solid fa-barcode'" class="text-amber-300"></i>
        <p class="flex-1 min-w-0 text-sm font-semibold text-amber-50">
          {{ actual.estado === 'buscando' ? 'Buscando el código…' : actual.estado === 'encontrado' ? 'Producto nuevo: confirmá el precio' : 'No está en el catálogo' }}
          <span class="block text-xs font-normal font-mono-data text-amber-200/80">{{ actual.codigo }}<template v-if="pendientes.length > 1"> · {{ pendientes.length - 1 }} más en espera</template></span>
        </p>
        <button type="button" class="w-11 h-11 -my-2 -mr-1 rounded-xl text-amber-200 transition-colors hover:bg-white/10" aria-label="Descartar código" @click="emit('descartar', actual.id)">
          <i class="fa-solid fa-xmark"></i>
        </button>
      </div>
      <form v-if="actual.estado !== 'buscando'" :key="actual.id" class="mt-2 space-y-2" @submit.prevent="confirmar">
        <input v-model="actual.nombre" type="text" placeholder="Nombre del producto" aria-label="Nombre del producto" class="campo w-full">
        <p v-if="actual.fuentes.length" class="text-xs text-amber-200/90">
          <span v-for="f in actual.fuentes" :key="f.fuente" class="mr-3">{{ f.fuente }} <b class="font-mono-data">{{ fc(f.precio) }}</b></span>
        </p>
        <div class="flex gap-2">
          <input v-model="actual.precio" type="text" inputmode="decimal" placeholder="Precio $" aria-label="Precio" class="campo flex-1 min-w-0 font-mono-data">
          <input v-model="actual.cantidad" type="text" inputmode="numeric" aria-label="Cantidad" class="campo w-16 text-center font-mono-data">
          <button type="submit" class="pos-btn-primary h-12 px-5 text-sm">Agregar</button>
        </div>
        <p v-if="falta" role="alert" class="text-xs font-semibold text-rose-300">Completá el nombre y un precio mayor a cero.</p>
      </form>
    </div>
  </Transition>
</template>

<style scoped>
.campo { @apply h-12 px-3 text-[16px] rounded-xl border border-amber-400/25 bg-white/[0.04] text-slate-100 placeholder:text-amber-200/50; }
.campo:focus { border-color: rgba(251, 191, 36, 0.6); background: rgba(255, 255, 255, 0.06); box-shadow: 0 0 0 4px rgba(245, 158, 11, 0.12); outline: none; }
.aviso-enter-active { transition: transform 280ms cubic-bezier(0.16, 1, 0.3, 1), opacity 200ms; }
.aviso-leave-active { transition: opacity 120ms; }
.aviso-enter-from { opacity: 0; transform: translateY(-12px); }
.aviso-leave-to { opacity: 0; }
</style>
