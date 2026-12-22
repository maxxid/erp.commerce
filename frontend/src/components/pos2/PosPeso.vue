<script setup>
import { nextTick, ref, watch } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'
import { formatoPeso } from '@/composables/pos/numeros'
import PosSheet from '@/components/pos2/PosSheet.vue'

const props = defineProps({
  item: { type: Object, default: null },
  venta: { type: Object, required: true },
})
const emit = defineEmits(['cerrar'])

const { cambiarPeso, cambiarImporte, cambiarModo, cambiarCantidad, quitar } = props.venta
const ATAJOS = [0.1, 0.25, 0.5, 1]
const importe = ref('')
const peso = ref('')
const campoImporte = ref(null)

function leer() {
  importe.value = props.item?._importe != null ? String(props.item._importe).replace('.', ',') : ''
  peso.value = props.item?.peso != null ? String(props.item.peso).replace('.', ',') : ''
}

watch(() => props.item?._uid, async uid => {
  if (!uid) return
  leer()
  await nextTick()
  campoImporte.value?.focus()
  campoImporte.value?.select()
})

function escribirImporte() {
  cambiarImporte(props.item, importe.value)
  peso.value = props.item.peso != null ? String(props.item.peso).replace('.', ',') : ''
}
function escribirPeso(valor) {
  cambiarPeso(props.item, valor)
  importe.value = props.item._importe != null ? String(props.item._importe).replace('.', ',') : ''
}
function elegirPeso(kg) {
  escribirPeso(kg)
  peso.value = String(kg).replace('.', ',')
}
function modo(porKilo) {
  cambiarModo(props.item, porKilo)
  leer()
}
</script>

<template>
  <PosSheet :model-value="!!item" titulo="Peso o importe" @update:model-value="emit('cerrar')">
    <form v-if="item" class="px-4 pb-4 space-y-4" @submit.prevent="emit('cerrar')">
      <div>
        <p class="font-semibold text-slate-900 dark:text-white">{{ item.nombre }}</p>
        <p class="text-sm text-slate-500 dark:text-slate-400"><span class="font-mono-data">{{ fc(item.precio_unitario) }}</span> {{ item.por_kilo ? 'por kilo' : 'por unidad' }}</p>
      </div>

      <div v-if="item.tipo_venta === 'ambos'" class="grid grid-cols-2 gap-1 p-1 rounded-xl bg-slate-100 dark:bg-slate-800">
        <button
          v-for="o in [[true, 'Por kilo'], [false, 'Por unidad']]" :key="o[1]" type="button" :aria-pressed="item.por_kilo === o[0]"
          class="h-10 rounded-lg text-sm font-semibold" :class="item.por_kilo === o[0] ? 'bg-white dark:bg-slate-950 text-slate-900 dark:text-white' : 'text-slate-500 dark:text-slate-400'"
          @click="modo(o[0])"
        >{{ o[1] }}</button>
      </div>

      <template v-if="item.por_kilo">
        <div class="grid grid-cols-2 gap-3">
          <label>
            <span class="etiqueta">Importe $</span>
            <input ref="campoImporte" v-model="importe" type="text" inputmode="decimal" class="campo" @input="escribirImporte">
          </label>
          <label>
            <span class="etiqueta">Peso en kg</span>
            <input v-model="peso" type="text" inputmode="decimal" class="campo" @input="escribirPeso(peso)">
          </label>
        </div>
        <div class="grid grid-cols-4 gap-2">
          <button
            v-for="kg in ATAJOS" :key="kg" type="button"
            class="h-11 rounded-xl border text-sm font-semibold" :class="item.peso === kg ? 'border-brand-600 bg-brand-50 text-brand-800 dark:bg-brand-900/40 dark:text-brand-100' : 'border-slate-200 dark:border-slate-700'"
            @click="elegirPeso(kg)"
          >{{ kg < 1 ? `${kg * 1000} g` : formatoPeso(kg) }}</button>
        </div>
      </template>
      <label v-else class="block">
        <span class="etiqueta">Cantidad</span>
        <input :value="item.cantidad" type="text" inputmode="numeric" class="campo" @change="cambiarCantidad(item, $event.target.value)">
      </label>

      <div class="flex gap-2">
        <button type="button" class="h-14 px-5 rounded-2xl text-sm font-semibold text-red-700 dark:text-red-300 border border-slate-200 dark:border-slate-700" @click="quitar(item); emit('cerrar')">Quitar</button>
        <button type="submit" class="flex-1 h-14 rounded-2xl bg-brand-600 text-white text-base font-bold">Listo</button>
      </div>
    </form>
  </PosSheet>
</template>

<style scoped>
.etiqueta { @apply block mb-1 text-xs font-semibold text-slate-600 dark:text-slate-300; }
.campo { @apply w-full h-14 px-3 text-xl font-bold font-mono-data rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-950; }
</style>
