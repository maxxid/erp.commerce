<script setup>
import { computed } from 'vue'
import { formatCurrency as fc, formatDateTime } from '@/composables/useUtils'
import { etiquetaMedio } from '@/composables/mediosPago'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseButton from '@/components/ui/BaseButton.vue'

const props = defineProps({
  venta: { type: Object, required: true },
  puedeFacturar: { type: Boolean, default: false },
  puedeCobrar: { type: Boolean, default: false },
  ocupada: { type: String, default: '' }, // '', 'facturar', 'confirmar', 'anular'
})
defineEmits(['ticket', 'factura', 'facturar', 'corregir', 'anular', 'confirmar'])

const cobrada = computed(() => props.venta.estado === 'confirmada')
const factura = computed(() => props.venta.factura)
const variante = computed(() => ({ confirmada: 'success', pendiente: 'warning', anulada: 'danger' })[props.venta.estado] || 'default')
const nombreEstado = computed(() => ({ confirmada: 'Cobrada', pendiente: 'Sin cobrar', anulada: 'Anulada' })[props.venta.estado] || props.venta.estado)

function cantidad(item) {
  return item.por_kilo ? `${Number(item.peso || 0).toLocaleString('es-AR')} kg` : `${Number(item.cantidad).toLocaleString('es-AR')} u`
}
</script>

<template>
  <div class="flex flex-col min-h-0">
    <div class="px-5 pt-1 pb-4">
      <div class="flex items-center gap-2 flex-wrap">
        <BaseBadge :variant="variante" size="xs">{{ nombreEstado }}</BaseBadge>
        <BaseBadge v-if="venta.modificada_en" variant="warning" size="xs">Medio corregido</BaseBadge>
      </div>
      <p
        class="mt-2 text-3xl font-bold tabular-nums"
        :class="venta.estado === 'anulada' ? 'line-through text-slate-400 dark:text-slate-500' : 'text-slate-900 dark:text-white'"
      >{{ fc(venta.total) }}</p>
      <p class="mt-1 text-sm text-slate-500 dark:text-slate-400">{{ formatDateTime(venta.fecha) }}</p>
    </div>

    <dl class="px-5 py-3 border-y border-slate-100 dark:border-slate-800 grid grid-cols-2 gap-3 text-sm">
      <div class="min-w-0">
        <dt class="text-xs text-slate-500 dark:text-slate-400">{{ cobrada ? 'Pagó con' : 'Medio de pago' }}</dt>
        <dd class="font-semibold truncate">{{ etiquetaMedio(venta.medio_pago) }}</dd>
      </div>
      <div class="min-w-0">
        <dt class="text-xs text-slate-500 dark:text-slate-400">Cliente</dt>
        <dd class="font-semibold truncate">{{ venta.cliente_nombre || venta.comprador_cuit || 'Consumidor final' }}</dd>
      </div>
    </dl>

    <ul class="px-5 divide-y divide-slate-100 dark:divide-slate-800">
      <li v-for="item in venta.items" :key="item.id" class="py-2.5 flex items-start gap-3 text-sm">
        <div class="min-w-0 flex-1">
          <p class="font-medium text-slate-800 dark:text-slate-100">{{ item.producto_nombre || 'Producto borrado' }}</p>
          <p class="text-xs text-slate-500 dark:text-slate-400 tabular-nums">
            {{ cantidad(item) }} a {{ fc(item.precio_unitario) }}
            <span v-if="item.oferta_info" class="font-semibold text-orange-600 dark:text-orange-400">{{ item.oferta_info }}</span>
          </p>
        </div>
        <span class="shrink-0 font-semibold tabular-nums">{{ fc(item.subtotal) }}</span>
      </li>
      <li v-if="!venta.items?.length" class="py-4 text-sm text-slate-500 dark:text-slate-400">Esta venta no tiene productos.</li>
      <li v-if="venta.descuento > 0" class="py-2.5 flex justify-between text-sm">
        <span>Descuento</span>
        <span class="font-semibold tabular-nums text-red-600 dark:text-red-400">− {{ fc(venta.descuento) }}</span>
      </li>
    </ul>

    <div class="p-5 mt-auto space-y-2 border-t border-slate-100 dark:border-slate-800">
      <BaseButton v-if="venta.estado === 'pendiente' && puedeCobrar" variant="primary" block :loading="ocupada === 'confirmar'" @click="$emit('confirmar')">
        <i class="fa-solid fa-check"></i> Cobrar en efectivo
      </BaseButton>
      <BaseButton v-if="factura" variant="secondary" block @click="$emit('factura')">
        <i class="fa-solid" :class="factura.estado === 'emitida' ? 'fa-file-signature' : 'fa-triangle-exclamation text-amber-500'"></i>
        {{ factura.estado === 'emitida' ? 'Ver factura' : `Factura ${factura.estado}: ver` }}
      </BaseButton>
      <BaseButton v-else-if="cobrada && puedeFacturar" variant="primary" block :loading="ocupada === 'facturar'" @click="$emit('facturar')">
        <i class="fa-solid fa-file-invoice"></i> Emitir factura
      </BaseButton>
      <div class="grid gap-2" :class="cobrada ? 'grid-cols-2' : ''">
        <BaseButton variant="secondary" block @click="$emit('ticket')">
          <i class="fa-solid fa-receipt"></i> Ver ticket
        </BaseButton>
        <BaseButton v-if="cobrada" variant="secondary" block @click="$emit('corregir')">
          <i class="fa-solid fa-money-bill-transfer"></i> Corregir medio
        </BaseButton>
      </div>
      <button
        v-if="cobrada"
        type="button"
        :disabled="ocupada === 'anular'"
        class="w-full min-h-[44px] md:min-h-[36px] rounded-lg text-sm font-semibold text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-900/20 transition-colors disabled:opacity-50"
        @click="$emit('anular')"
      >{{ ocupada === 'anular' ? 'Anulando…' : 'Anular venta' }}</button>
    </div>
  </div>
</template>
