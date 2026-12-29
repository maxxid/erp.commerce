<script setup>
import { ref, watch } from 'vue'
import api from '@/services/api'
import { fechaLocalAR, formatCurrency as fc, formatDateTime, formatTimeShort, parseFechaUTC } from '@/composables/useUtils'
import PosSheet from '@/components/pos2/PosSheet.vue'

const props = defineProps({ modelValue: { type: Boolean, default: false } })
const emit = defineEmits(['update:modelValue', 'ticket', 'editar'])

const MS_EDITABLE = 60000
const ventas = ref([])
const estado = ref('cargando')

async function cargar() {
  estado.value = 'cargando'
  try {
    ventas.value = await api.get(`/api/ventas?page_size=10&estado=confirmada&fecha_desde=${fechaLocalAR(new Date())}`)
    estado.value = 'listo'
  } catch {
    estado.value = 'error'
  }
}
watch(() => props.modelValue, abierto => { if (abierto) cargar() })

const editable = v => Date.now() - parseFechaUTC(v.created_at).getTime() < MS_EDITABLE

function ticket(v) {
  emit('ticket', {
    numero: v.numero,
    fecha: formatDateTime(v.fecha),
    items: v.items.map(i => ({ ...i, nombre: i.producto_nombre })),
    total: v.total,
    descuento: v.descuento || 0,
    medio_pago: v.medio_pago,
    cliente: v.cliente_nombre || '',
    sucursal: '',
    venta_id: v.id,
  })
}
</script>

<template>
  <PosSheet :model-value="modelValue" titulo="Ventas de hoy" @update:model-value="emit('update:modelValue', $event)">
    <p v-if="estado === 'cargando'" class="px-4 py-10 text-center text-sm text-slate-400"><i class="fa-solid fa-circle-notch fa-spin mr-2"></i>Cargando…</p>
    <div v-else-if="estado === 'error'" class="px-4 py-8 text-center text-sm text-slate-200">
      <p>No se pudieron traer las ventas.</p>
      <button type="button" class="pos-btn-primary mt-3 h-11 px-5 text-sm" @click="cargar">Reintentar</button>
    </div>
    <p v-else-if="!ventas.length" class="px-4 py-10 text-center text-sm text-slate-400">Todavía no hay ventas hoy.</p>
    <template v-else>
    <ul class="px-4 pb-4 divide-y divide-white/[0.06]">
      <li v-for="v in ventas" :key="v.id" class="flex items-center gap-2 py-2">
        <button type="button" class="flex-1 min-w-0 py-1 text-left" @click="ticket(v)">
          <span class="block text-sm font-bold font-mono-data text-white">{{ fc(v.total) }}</span>
          <span class="block truncate text-xs text-slate-400">{{ formatTimeShort(v.fecha) }} · {{ v.items.length }} {{ v.items.length === 1 ? 'producto' : 'productos' }} · {{ v.cliente_nombre || 'Consumidor final' }}</span>
        </button>
        <button v-if="editable(v)" type="button" class="h-11 px-3 rounded-xl border border-amber-400/25 bg-amber-500/10 text-sm font-semibold text-amber-200 transition hover:bg-amber-500/15" @click="emit('editar', v)">Corregir</button>
        <button type="button" class="w-11 h-11 rounded-xl text-slate-400 transition hover:bg-white/10 hover:text-white" :aria-label="`Ver ticket ${v.numero}`" @click="ticket(v)"><i class="fa-solid fa-receipt"></i></button>
      </li>
    </ul>
    <p class="px-4 pb-4 text-xs text-slate-400">Solo se puede corregir una venta durante el primer minuto después de cobrarla.</p>
    </template>
  </PosSheet>
</template>
