<script setup>
import { computed } from 'vue'
import { formatCurrency as fc, formatDateShort as fd } from '@/composables/useUtils'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { nombreFuenteDe } from './fuentes'

const props = defineProps({
  producto: { type: Object, required: true },
  precioMasBajo: { type: Object, default: null },
  ahorro: { type: Number, default: null },
  porcentaje: { type: Number, default: null },
  descargandoPdf: { type: Boolean, default: false },
  mostrarProveedores: { type: Boolean, default: true }
})

const emit = defineEmits(['descargar-pdf', 'abrir-fuente', 'ver-proveedor'])

const nombreBajo = computed(() => nombreFuenteDe(props.precioMasBajo))
const convieneOnline = computed(() => props.ahorro !== null && props.ahorro >= 0)
const tieneStock = computed(() => props.producto.stock !== null && props.producto.stock !== undefined)
const proveedores = computed(() => (Array.isArray(props.producto.proveedores) ? props.producto.proveedores : []))
</script>

<template>
  <div class="space-y-4">
    <div class="flex items-start gap-4">
      <div v-if="producto.imagen" class="w-[72px] h-[72px] rounded-xl overflow-hidden bg-slate-100 dark:bg-slate-800 flex-shrink-0">
        <img :src="producto.imagen" :alt="producto.nombre" class="w-full h-full object-cover">
      </div>
      <div v-else class="w-[72px] h-[72px] rounded-xl bg-slate-100 dark:bg-slate-800 flex items-center justify-center flex-shrink-0">
        <i class="fa-solid fa-box text-slate-400 text-xl"></i>
      </div>

      <div class="min-w-0 flex-1">
        <h2 class="text-lg md:text-xl font-bold text-slate-900 dark:text-white leading-tight text-balance">{{ producto.nombre }}</h2>
        <div class="mt-2 flex flex-wrap items-center gap-2">
          <BaseBadge v-if="producto.id" variant="brand" size="sm">
            <i class="fa-solid fa-box text-[10px]"></i>
            En tu catálogo
          </BaseBadge>
          <BaseBadge v-if="tieneStock" :variant="producto.stock > 0 ? 'success' : 'danger'" size="sm">
            {{ producto.stock > 0 ? `Stock ${producto.stock}` : 'Sin stock' }}
          </BaseBadge>
          <span v-if="producto.marca" class="text-xs text-slate-500 dark:text-slate-400 truncate">{{ producto.marca }}</span>
        </div>
        <p v-if="producto.ultima_compra && mostrarProveedores" class="mt-2 text-xs text-slate-500 dark:text-slate-400 flex items-center gap-1.5 flex-wrap">
          <i class="fa-solid fa-clock"></i>
          Última compra: <strong class="font-medium text-slate-700 dark:text-slate-300">{{ fd(producto.ultima_compra.fecha) }}</strong>
          <span v-if="producto.ultima_compra.numero" class="font-mono-data text-slate-500 dark:text-slate-400">({{ producto.ultima_compra.numero }})</span>
        </p>
      </div>
    </div>

    <dl class="rounded-xl border border-slate-200 dark:border-slate-700 divide-y divide-slate-100 dark:divide-slate-800 overflow-hidden">
      <div class="flex items-center justify-between gap-3 px-4 py-3">
        <dt class="min-w-0 text-xs font-medium text-slate-500 dark:text-slate-400">Tu precio de venta</dt>
        <dd class="whitespace-nowrap shrink-0 font-mono-data text-lg font-bold text-brand-600 dark:text-brand-400">{{ fc(producto.precio_local) }}</dd>
      </div>
      <div class="flex items-center justify-between gap-3 px-4 py-3">
        <dt class="min-w-0 text-xs font-medium text-slate-500 dark:text-slate-400">Costo actual</dt>
        <dd class="whitespace-nowrap shrink-0 font-mono-data text-base font-bold text-slate-700 dark:text-slate-200">{{ fc(producto.precio_costo) }}</dd>
      </div>
      <div v-if="precioMasBajo" class="flex items-center justify-between gap-3 px-4 py-3 bg-emerald-50/70 dark:bg-emerald-900/20">
        <dt class="min-w-0 text-xs font-medium text-emerald-700 dark:text-emerald-400">
          Online más barato <span class="font-normal">· {{ nombreBajo }}</span>
        </dt>
        <dd class="whitespace-nowrap shrink-0 font-mono-data text-xl font-bold text-emerald-700 dark:text-emerald-300">{{ fc(precioMasBajo.precio) }}</dd>
      </div>
    </dl>

    <div
      v-if="precioMasBajo && ahorro !== null"
      class="flex items-start gap-2.5 rounded-xl px-4 py-3 text-sm font-semibold leading-snug"
      :class="convieneOnline
        ? 'bg-emerald-50 dark:bg-emerald-950/30 text-emerald-800 dark:text-emerald-300'
        : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'"
    >
      <i class="fa-solid mt-0.5" :class="convieneOnline ? 'fa-arrow-trend-down' : 'fa-arrow-trend-up'"></i>
      <p v-if="convieneOnline">
        Comprar online hoy te deja <strong class="font-mono-data">{{ fc(ahorro) }}</strong> por unidad de margen<span v-if="porcentaje !== null"> ({{ porcentaje }}%)</span>.
      </p>
      <p v-else>
        Tu precio está <strong class="font-mono-data">{{ fc(Math.abs(ahorro)) }}</strong> por debajo del online más barato ({{ nombreBajo }}).
      </p>
    </div>

    <div class="flex flex-wrap gap-2">
      <BaseButton variant="secondary" size="md" :loading="descargandoPdf" @click="emit('descargar-pdf')">
        <i v-if="!descargandoPdf" class="fa-solid fa-file-pdf"></i>
        Ficha PDF
      </BaseButton>
      <BaseButton v-if="precioMasBajo?.url" variant="primary" size="md" @click="emit('abrir-fuente', precioMasBajo.url)">
        <i class="fa-solid fa-arrow-up-right-from-square"></i>
        Ver en {{ nombreBajo }}
      </BaseButton>
    </div>

    <div v-if="mostrarProveedores && proveedores.length" class="hidden sm:block pt-3 border-t border-slate-100 dark:border-slate-800">
      <p class="text-xs font-medium text-slate-500 dark:text-slate-400 mb-2">Proveedores</p>
      <div class="flex flex-wrap gap-2">
        <button
          v-for="prov in proveedores"
          :key="prov.id"
          type="button"
          class="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 transition-colors text-xs font-medium text-slate-700 dark:text-slate-300"
          :aria-label="`Ver productos de ${prov.nombre}`"
          @click="emit('ver-proveedor', prov)"
        >
          <i class="fa-solid fa-truck text-slate-500 dark:text-slate-400"></i>
          {{ prov.nombre }}
          <span v-if="prov.costo" class="text-emerald-700 dark:text-emerald-400 font-mono-data">{{ fc(prov.costo) }}</span>
          <BaseBadge v-if="prov.es_principal" variant="warning" size="xs">Principal</BaseBadge>
        </button>
      </div>
    </div>
  </div>
</template>
