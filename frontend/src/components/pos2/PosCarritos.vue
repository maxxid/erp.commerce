<script setup>
import { ref } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'
import { useToastStore } from '@/stores/toasts'
import PosSheet from '@/components/pos2/PosSheet.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  venta: { type: Object, required: true },
})
const emit = defineEmits(['update:modelValue'])

const { carritoStore, vaciar } = props.venta
const toast = useToastStore()
const nombre = ref('')
const editando = ref(null)
const nombreEditado = ref('')
const confirmando = ref(null)

function cerrar() {
  confirmando.value = null
  emit('update:modelValue', false)
}

function crear() {
  if (!carritoStore.crear(nombre.value)) {
    toast.warning('No se pueden tener más de 12 carritos abiertos a la vez')
    return
  }
  nombre.value = ''
  cerrar()
}
function activar(id) {
  carritoStore.activar(id)
  cerrar()
}
function editar(c) {
  editando.value = c.id
  nombreEditado.value = c.nombre
}
function renombrar() {
  if (editando.value) carritoStore.renombrar(editando.value, nombreEditado.value)
  editando.value = null
}
function pedir(c, accion) {
  if (accion === 'eliminar' && !c.items.length) carritoStore.eliminar(c.id)
  else confirmando.value = { id: c.id, accion }
}
function confirmar(c) {
  if (confirmando.value.accion === 'vaciar') vaciar(c.id)
  else carritoStore.eliminar(c.id)
  confirmando.value = null
}
const demorado = c => carritoStore.sospechosos.some(s => s.id === c.id)
</script>

<template>
  <PosSheet :model-value="modelValue" titulo="Carritos abiertos" @update:model-value="cerrar">
    <ul class="px-2 pb-1 space-y-1.5">
      <li v-for="c in carritoStore.carritos" :key="c.id" class="flex items-center gap-1 rounded-2xl border transition-colors" :class="c.id === carritoStore.activoId ? 'border-brand-400/30 bg-brand-500/[0.12]' : 'border-white/[0.06] bg-white/[0.03]'">
        <input
          v-if="editando === c.id" v-model="nombreEditado" maxlength="40" aria-label="Nombre del carrito" autofocus
          class="pos-input flex-1 min-w-0 m-2 h-11 px-3 text-[16px]"
          @keydown.enter="renombrar" @keydown.esc.stop="editando = null" @blur="renombrar"
        >
        <button v-else type="button" class="flex-1 min-w-0 flex items-center gap-3 px-3 py-3 text-left" @click="activar(c.id)">
          <span class="flex-1 min-w-0">
            <span class="block truncate text-sm font-semibold text-slate-100">{{ c.nombre }}</span>
            <span class="block text-xs" :class="demorado(c) ? 'font-semibold text-amber-300' : 'text-slate-400'">
              {{ c.items.length ? `${c.items.length} producto${c.items.length === 1 ? '' : 's'} · abierto ${carritoStore.antiguedad(c.creado)}` : 'Vacío' }}
            </span>
          </span>
          <span v-if="c.items.length" class="text-sm font-bold font-mono-data text-white">{{ fc(c.total) }}</span>
        </button>
        <template v-if="confirmando?.id === c.id">
          <button type="button" class="pos-btn-primary h-11 px-3 text-sm" @click="confirmar(c)">{{ confirmando.accion === 'vaciar' ? 'Vaciar' : 'Eliminar' }}</button>
          <button type="button" class="h-11 px-3 rounded-xl text-sm font-semibold text-slate-300 hover:bg-white/10" @click="confirmando = null">No</button>
        </template>
        <template v-else>
          <button type="button" class="accion" :aria-label="`Renombrar ${c.nombre}`" @click="editar(c)"><i class="fa-solid fa-pen"></i></button>
          <button v-if="c.items.length" type="button" class="accion" :aria-label="`Vaciar ${c.nombre}`" @click="pedir(c, 'vaciar')"><i class="fa-solid fa-broom"></i></button>
          <button v-if="carritoStore.cantidadCarritos > 1" type="button" class="accion" :aria-label="`Eliminar ${c.nombre}`" @click="pedir(c, 'eliminar')"><i class="fa-solid fa-trash-can"></i></button>
        </template>
      </li>
    </ul>
    <form class="flex items-center gap-2.5 border-t border-white/[0.06] px-3.5 py-3" @submit.prevent="crear">
      <input v-model="nombre" maxlength="40" placeholder="Mesa 2, Mostrador…" aria-label="Nombre del carrito nuevo" class="pos-input flex-1 min-w-0 h-12 px-3 text-[16px]">
      <button type="submit" class="pos-btn-primary h-12 px-5 text-sm">Abrir otro</button>
    </form>
  </PosSheet>
</template>

<style scoped>
.accion { @apply w-10 h-11 shrink-0 rounded-xl text-xs text-slate-400 transition-colors hover:bg-white/10 hover:text-white; }
</style>
