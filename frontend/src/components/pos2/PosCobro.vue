<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'
import { esMercadoPago } from '@/composables/pos/useCobroVenta'
import { aNumero } from '@/composables/pos/numeros'

const props = defineProps({
  venta: { type: Object, required: true },
  cobro: { type: Object, required: true },
  columna: { type: Boolean, default: false },
})

const { carrito, recalcular } = props.venta
const {
  medios, clientes, banco, procesando, error, vuelto, falta, admiteMixto,
  parteEfectivo, resto, sugerencias, esEfectivo, recibido, cobrar,
} = props.cobro

const grupo = ref(null)
const boton = ref(null)
const botonesMedio = ref([])
const extrasAbiertos = ref(false)
const pideCliente = computed(() => carrito.value.medio_pago === 'cta_corriente')
const conMercadoPago = computed(() => esMercadoPago(carrito.value.medio_pago))
const resumenExtras = computed(() => {
  const partes = []
  const cliente = clientes.value.find(c => c.id === carrito.value.cliente_id)
  if (cliente) partes.push(cliente.nombre)
  if (aNumero(carrito.value.descuento)) partes.push(`−${fc(aNumero(carrito.value.descuento))}`)
  if (carrito.value.comprador_cuit) partes.push('CUIT cargado')
  return partes.join(' · ')
})
const textoBoton = computed(() => {
  if (procesando.value) return 'Registrando…'
  if (['mercadopago_qr', 'qr_interop'].includes(carrito.value.medio_pago)) return 'Generar QR'
  return props.columna ? 'Cobrar' : `Cobrar ${fc(carrito.value.total)}`
})

function elegir(valor, enfocar = false) {
  carrito.value.medio_pago = valor
  if (!enfocar) return
  nextTick(() => {
    const i = medios.value.findIndex(m => m.value === valor)
    botonesMedio.value[i]?.focus()
  })
}

const descuento = ref('')
watch(() => [carrito.value.id, carrito.value.descuento], () => {
  const actual = aNumero(carrito.value.descuento)
  if (aNumero(descuento.value) !== actual) descuento.value = actual ? String(actual).replace('.', ',') : ''
}, { immediate: true })

function cambiarDescuento() {
  carrito.value.descuento = aNumero(descuento.value)
  recalcular()
}

function alTeclearMedio(e) {
  const lista = medios.value.map(m => m.value)
  const i = lista.indexOf(carrito.value.medio_pago)
  if (/^[1-7]$/.test(e.key) && lista[e.key - 1]) elegir(lista[e.key - 1], true)
  else if (['ArrowRight', 'ArrowDown'].includes(e.key)) elegir(lista[i < 0 ? 0 : (i + 1) % lista.length], true)
  else if (['ArrowLeft', 'ArrowUp'].includes(e.key)) elegir(lista[i < 0 ? lista.length - 1 : (i - 1 + lista.length) % lista.length], true)
  else if (e.key === 'Enter') boton.value?.focus()
  else return
  e.preventDefault()
}

defineExpose({
  enfocarMedios: () => {
    const i = medios.value.findIndex(m => m.value === carrito.value.medio_pago)
    const activo = i >= 0 ? botonesMedio.value[i] : null
    ;(activo || grupo.value)?.focus()
  },
})
</script>

<template>
  <div class="flex flex-col" :class="columna ? '' : 'flex-1'">
    <div class="px-4" :class="columna ? 'space-y-2 pt-3 pb-1 max-h-[46dvh] overflow-y-auto' : 'space-y-4 pt-1 pb-4 flex-1'">
      <div v-if="!columna" class="text-center py-1">
        <p class="text-sm text-slate-500 dark:text-slate-400">Total a cobrar</p>
        <p class="text-4xl font-bold font-mono-data text-slate-900 dark:text-white">{{ fc(carrito.total) }}</p>
      </div>

      <div
        ref="grupo" role="radiogroup" aria-label="Medio de pago" tabindex="-1"
        class="grid gap-2 rounded-xl" :class="columna ? 'grid-cols-4' : 'grid-cols-3'" @keydown="alTeclearMedio"
      >
        <button
          v-for="(m, i) in medios" :key="m.value" :ref="el => { if (el) botonesMedio[i] = el }" type="button" role="radio"
          :tabindex="carrito.medio_pago === m.value ? 0 : -1"
          :aria-checked="carrito.medio_pago === m.value"
          :aria-label="m.label"
          :title="columna ? `${m.label} · tecla ${i + 1}` : undefined"
          class="flex flex-col items-center justify-center gap-1 rounded-xl border-2 font-semibold leading-tight text-center transition-colors duration-150"
          :class="[
            columna ? 'min-h-[46px] text-[11px]' : 'min-h-[64px] px-1 text-xs',
            carrito.medio_pago === m.value
              ? 'border-brand-600 bg-brand-50 text-brand-800 dark:bg-brand-900/40 dark:text-brand-100 dark:border-brand-400'
              : 'border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300',
          ]"
          @click="elegir(m.value)"
        ><i class="fa-solid" :class="[m.icon, columna ? 'text-sm' : 'text-base']"></i>{{ columna ? m.corto : m.label }}</button>
      </div>

      <div v-if="esEfectivo && carrito.total > 0" class="space-y-2">
        <div class="flex items-stretch gap-2">
          <label class="flex-1 min-w-0">
            <span :class="columna ? 'sr-only' : 'etiqueta'">Paga con</span>
            <span class="relative block">
              <span class="absolute left-3 top-1/2 -translate-y-1/2 font-bold text-slate-400">$</span>
              <input v-model="carrito.recibido" type="text" inputmode="decimal" :placeholder="columna ? 'Paga con' : 'Exacto'" class="campo pl-8 font-bold font-mono-data" @keydown.enter="boton?.focus()">
            </span>
          </label>
          <div class="flex-1 min-w-0 flex flex-col justify-end items-end" aria-live="polite">
            <template v-if="recibido">
              <span class="text-xs font-semibold" :class="falta ? 'text-red-700 dark:text-red-300' : 'text-slate-500 dark:text-slate-400'">{{ falta ? 'Falta' : 'Vuelto' }}</span>
              <span class="text-2xl font-bold font-mono-data" :class="falta ? 'text-red-700 dark:text-red-300' : 'text-emerald-700 dark:text-emerald-400'">{{ fc(falta || vuelto) }}</span>
            </template>
          </div>
        </div>
        <div class="flex gap-2 overflow-x-auto no-scrollbar">
          <button
            v-for="s in sugerencias" :key="s" type="button"
            class="shrink-0 px-3 rounded-xl border text-sm font-semibold font-mono-data transition-colors"
            :class="[columna ? 'h-9' : 'h-11', recibido === s ? 'border-emerald-600 bg-emerald-50 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-200' : 'border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200']"
            @click="carrito.recibido = String(s)"
          >$ {{ s.toLocaleString('es-AR') }}</button>
          <button v-if="carrito.recibido" type="button" class="shrink-0 px-3 text-sm font-semibold text-slate-500" @click="carrito.recibido = ''">Borrar</button>
        </div>
      </div>

      <div v-if="carrito.medio_pago === 'transferencia' && (banco.alias || banco.nombre)" class="rounded-xl bg-slate-100 dark:bg-slate-800 px-4 py-3 text-sm">
        <p v-if="banco.alias" class="font-bold font-mono-data select-all break-all">{{ banco.alias }}</p>
        <p class="text-slate-600 dark:text-slate-300">{{ [banco.titular, banco.nombre].filter(Boolean).join(' · ') }}</p>
      </div>

      <label v-if="admiteMixto && carrito.total > 0" class="flex items-center gap-3">
        <span class="flex-1 text-sm text-slate-600 dark:text-slate-300">
          Parte en efectivo
          <span v-if="parteEfectivo" class="block text-xs">Resto: <b class="font-mono-data">{{ fc(resto) }}</b></span>
        </span>
        <span class="relative w-36">
          <span class="absolute left-3 top-1/2 -translate-y-1/2 font-bold text-slate-400">$</span>
          <input v-model="carrito.efectivo_pagado" type="text" inputmode="decimal" placeholder="0" class="campo pl-8 text-right font-mono-data">
        </span>
      </label>

      <label v-if="pideCliente" class="block">
        <span class="etiqueta">Cliente de la cuenta corriente</span>
        <select v-model="carrito.cliente_id" class="campo">
          <option value="">Elegir cliente…</option>
          <option v-for="c in clientes" :key="c.id" :value="c.id">{{ c.nombre }}</option>
        </select>
      </label>

      <div>
        <button type="button" class="w-full h-11 flex items-center gap-2 text-sm font-semibold text-slate-600 dark:text-slate-300" :aria-expanded="extrasAbiertos" @click="extrasAbiertos = !extrasAbiertos">
          <i class="fa-solid fa-chevron-right text-xs transition-transform duration-200" :class="extrasAbiertos ? 'rotate-90' : ''"></i>
          <span class="shrink-0">Cliente, descuento y factura</span>
          <span class="ml-auto min-w-0 truncate font-normal text-slate-500">{{ resumenExtras }}</span>
        </button>
        <div class="extras" :class="extrasAbiertos ? 'extras-abiertos' : ''">
          <div class="overflow-hidden" :inert="!extrasAbiertos">
            <div class="space-y-3 pt-1 pb-2 px-0.5">
              <label v-if="!pideCliente" class="block">
                <span class="etiqueta">Cliente</span>
                <select v-model="carrito.cliente_id" class="campo">
                  <option value="">Consumidor final</option>
                  <option v-for="c in clientes" :key="c.id" :value="c.id">{{ c.nombre }}</option>
                </select>
              </label>
              <div class="grid grid-cols-2 gap-3">
                <label class="block">
                  <span class="etiqueta">Descuento en $</span>
                  <input v-model="descuento" type="text" inputmode="decimal" placeholder="0" class="campo font-mono-data" @input="cambiarDescuento">
                </label>
                <label v-if="!conMercadoPago" class="block">
                  <span class="etiqueta">CUIT del comprador</span>
                  <input v-model.trim="carrito.comprador_cuit" type="text" inputmode="numeric" placeholder="20-12345678-9" class="campo font-mono-data">
                </label>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div class="shrink-0 px-4 pb-4 pt-2 space-y-2 bg-white dark:bg-slate-900" :class="columna ? 'rounded-b-2xl' : 'sticky bottom-0'">
      <p v-if="error" role="alert" class="px-3 py-2.5 rounded-xl bg-red-50 dark:bg-red-950/50 text-sm font-medium text-red-800 dark:text-red-200">{{ error }}</p>
      <div class="flex items-center gap-3">
        <p v-if="columna" class="flex-1 min-w-0">
          <span class="block text-xs font-semibold text-slate-600 dark:text-slate-300">Total</span>
          <span class="block text-2xl leading-tight font-bold font-mono-data text-slate-900 dark:text-white">{{ fc(carrito.total) }}</span>
        </p>
        <button
          ref="boton" type="button" :disabled="procesando || !carrito.items.length"
          class="h-14 rounded-2xl bg-emerald-700 hover:bg-emerald-800 text-white font-bold transition-[transform,background-color] active:scale-[0.98] disabled:bg-slate-200 disabled:text-slate-500 dark:disabled:bg-slate-800"
          :class="columna ? 'px-7 text-base' : 'w-full text-lg'"
          @click="cobrar"
        ><i v-if="procesando" class="fa-solid fa-circle-notch fa-spin mr-2"></i>{{ textoBoton }}</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.etiqueta { @apply block mb-1 text-xs font-semibold text-slate-600 dark:text-slate-300; }
.campo { @apply w-full h-12 px-3 text-[16px] rounded-xl border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-950 text-slate-900 dark:text-white; }
.campo.pl-8 { padding-left: 2rem; }
.extras { display: grid; grid-template-rows: 0fr; transition: grid-template-rows 240ms cubic-bezier(0.16, 1, 0.3, 1); }
.extras-abiertos { grid-template-rows: 1fr; }
</style>
