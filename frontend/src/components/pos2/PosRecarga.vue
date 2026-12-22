<script setup>
import { computed, ref, watch } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'
import { MEDIO_LABELS_CUENTA } from '@/composables/cajaCuentas'
import { aNumero, redondear } from '@/composables/pos/numeros'
import PosSheet from '@/components/pos2/PosSheet.vue'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  config: { type: Object, required: true },
})
const emit = defineEmits(['update:modelValue', 'agregar'])

const monto = ref('')
const cuenta = ref('')
const base = computed(() => props.config.monto_base || 1000)
const unidades = computed(() => aNumero(monto.value) / base.value)
const valido = computed(() => unidades.value > 0 && Number.isInteger(unidades.value))
const cargado = computed(() => (valido.value ? base.value * unidades.value : 0))
const precioUnidad = computed(() =>
  props.config.precio_venta_unidad || redondear(base.value * (1 + (props.config.adicional_pct || 0) / 100))
)
const total = computed(() => (valido.value ? redondear(precioUnidad.value * unidades.value) : 0))

watch(() => props.modelValue, abierto => {
  if (!abierto) return
  monto.value = String(base.value)
  cuenta.value = ''
})

function agregar() {
  if (!valido.value) return
  emit('agregar', {
    producto_id: props.config.producto_id,
    nombre: props.config.producto?.nombre || 'Recarga',
    codigo_barras: null,
    precio_unitario: precioUnidad.value,
    cantidad: unidades.value,
    oferta: null,
    tipo_venta: 'unidad',
    por_kilo: false,
    peso: null,
    medio_pago_carga: cuenta.value,
    _recarga: { monto_cargado: cargado.value, adicional: redondear(total.value - cargado.value), medio_pago_carga: cuenta.value },
  })
  emit('update:modelValue', false)
}
</script>

<template>
  <PosSheet :model-value="modelValue" titulo="Recarga de saldo" @update:model-value="emit('update:modelValue', $event)">
    <form class="px-4 pb-4 space-y-4" @submit.prevent="agregar">
      <label class="block">
        <span class="block mb-1 text-xs font-semibold text-slate-600 dark:text-slate-300">Monto a cargar</span>
        <input v-model="monto" type="text" inputmode="numeric" class="w-full h-14 px-3 text-2xl font-bold font-mono-data rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-950">
        <span class="block mt-1 text-xs" :class="valido ? 'text-slate-500' : 'font-semibold text-red-700 dark:text-red-300'">Múltiplos de {{ fc(base) }}</span>
      </label>
      <div class="grid grid-cols-5 gap-2">
        <button v-for="n in [1, 2, 3, 5, 10]" :key="n" type="button" class="h-11 rounded-xl border text-xs font-bold font-mono-data" :class="unidades === n ? 'border-brand-600 bg-brand-50 text-brand-800 dark:bg-brand-900/40 dark:text-brand-100' : 'border-slate-200 dark:border-slate-700'" @click="monto = String(base * n)">{{ (base * n).toLocaleString('es-AR') }}</button>
      </div>
      <label class="block">
        <span class="block mb-1 text-xs font-semibold text-slate-600 dark:text-slate-300">Sale de la cuenta</span>
        <select v-model="cuenta" class="w-full h-12 px-3 text-[16px] rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-950">
          <option value="">La configurada ({{ MEDIO_LABELS_CUENTA[config.medio_pago_carga] || config.medio_pago_carga }})</option>
          <option v-for="(label, valor) in MEDIO_LABELS_CUENTA" :key="valor" :value="valor">{{ label }}</option>
          <option value="manual">Ninguna: no descuenta de la caja</option>
        </select>
      </label>
      <button type="submit" :disabled="!valido" class="w-full h-14 rounded-2xl bg-brand-600 text-white text-base font-bold disabled:opacity-50">Agregar · se cobra {{ fc(total) }}</button>
    </form>
  </PosSheet>
</template>
