<script setup>
import { computed } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseSkeleton from '@/components/ui/BaseSkeleton.vue'

const props = defineProps({
  grupos: { type: Array, default: () => [] },
  totales: { type: Object, default: () => ({}) },
  aImprimir: { type: Number, default: 0 },
  seleccionados: { type: Set, default: () => new Set() },
  todosSeleccionados: { type: Boolean, default: false },
  totalFilas: { type: Number, default: 0 },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' },
  imprimiendo: { type: Boolean, default: false }
})

const emit = defineEmits(['toggle', 'toggle-todo', 'reintentar', 'explorar', 'imprimir'])

const tonos = {
  indigo: {
    stat: 'bg-brand-50 dark:bg-brand-950/30 border-brand-200 dark:border-brand-900',
    label: 'text-brand-700 dark:text-brand-300',
    value: 'text-brand-800 dark:text-brand-200',
    head: 'text-brand-700 dark:text-brand-300',
    pill: 'bg-brand-100 text-brand-800 dark:bg-brand-900/40 dark:text-brand-300',
    tag: 'bg-brand-100 text-brand-800 dark:bg-brand-900/40 dark:text-brand-300'
  },
  amber: {
    stat: 'bg-amber-50 dark:bg-amber-950/30 border-amber-200 dark:border-amber-900',
    label: 'text-amber-800 dark:text-amber-400',
    value: 'text-amber-900 dark:text-amber-200',
    head: 'text-amber-800 dark:text-amber-400',
    pill: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300',
    tag: 'bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300'
  },
  red: {
    stat: 'bg-red-50 dark:bg-red-950/30 border-red-200 dark:border-red-900',
    label: 'text-red-700 dark:text-red-400',
    value: 'text-red-800 dark:text-red-200',
    head: 'text-red-700 dark:text-red-400',
    pill: 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300',
    tag: 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300'
  },
  emerald: {
    stat: 'bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-900',
    label: 'text-emerald-800 dark:text-emerald-400',
    value: 'text-emerald-900 dark:text-emerald-200'
  }
}

const tono = clave => tonos[clave] || tonos.indigo

const stats = computed(() => [
  { id: 'nuevos', label: 'Nuevos', valor: props.totales?.sin_etiqueta || 0, clase: tono('indigo') },
  { id: 'cambiados', label: 'Precio cambió', valor: props.totales?.precio_cambiado || 0, clase: tono('amber') },
  { id: 'ofertas', label: 'Ofertas', valor: props.totales?.ofertas || 0, clase: tono('red') },
  { id: 'imprimir', label: 'A imprimir', valor: props.aImprimir || 0, clase: tono('emerald') }
])

const vacio = computed(() => !props.loading && !props.error && props.totalFilas === 0 && !props.grupos.some(g => g.filas?.length))

const esOferta = f => f.precio_oferta != null

function metaDe(f) {
  if (f.es_grupo) return `${f.variantes || 0} variantes · ${f.categoria_nombre || 'sin categoría'}`
  return [f.codigo_barras, f.categoria_nombre, f.sector_nombre || 'sin sector'].filter(Boolean).join(' · ')
}

function textoTag(grupo, f) {
  if (esOferta(f)) return `Oferta ${f.oferta_texto || ''}`.trim()
  if (grupo.clave === 'sin_etiqueta') return 'Nuevo'
  const dif = Number(f.diferencia) || 0
  return `Precio ${dif > 0 ? '+' : '−'}${fc(Math.abs(dif))}`
}

function tienePrecioAnterior(f) {
  if (esOferta(f)) return true
  return f.precio_etiqueta != null && f.diferencia != null && Number(f.diferencia) !== 0
}

function precioAnterior(f) {
  return esOferta(f) ? f.precio_venta : f.precio_etiqueta
}

function precioActual(f) {
  return esOferta(f) ? f.precio_oferta : f.precio_venta
}
</script>

<template>
  <BaseCard padding="none">
    <div class="px-5 py-4 border-b border-slate-100 dark:border-slate-800 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div class="min-w-0">
        <h2 class="font-display text-base font-bold text-slate-900 dark:text-white">Para imprimir hoy</h2>
        <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">Todo lo que no tiene la etiqueta al día, sin ventana de fechas</p>
      </div>
      <div class="flex items-center gap-1.5 flex-shrink-0">
        <BaseButton
          variant="primary"
          size="sm"
          class="xl:hidden min-h-[44px] sm:min-h-0 flex-1 sm:flex-none"
          :loading="imprimiendo"
          :disabled="!aImprimir || loading || !!error"
          @click="emit('imprimir')"
        >
          <i v-if="!imprimiendo" class="fa-solid fa-print"></i>
          Imprimir {{ aImprimir }}
        </BaseButton>
        <BaseButton
          variant="ghost"
          size="sm"
          class="min-h-[44px] sm:min-h-0"
          :disabled="!totalFilas || loading || !!error"
          @click="emit('toggle-todo')"
        >
          <i :class="todosSeleccionados ? 'fa-solid fa-square-minus' : 'fa-solid fa-square-check'"></i>
          <span class="hidden sm:inline">{{ todosSeleccionados ? 'Quitar selección' : 'Seleccionar todo' }}</span>
          <span class="sm:hidden">{{ todosSeleccionados ? 'Ninguno' : 'Todos' }}</span>
        </BaseButton>
      </div>
    </div>

    <div class="grid grid-cols-2 sm:grid-cols-4 gap-3 px-5 pt-4">
      <div v-for="s in stats" :key="s.id" class="rounded-xl border px-3 py-2.5" :class="s.clase.stat">
        <p class="text-[10px] font-bold uppercase tracking-wider" :class="s.clase.label">{{ s.label }}</p>
        <p class="font-mono-data text-2xl font-bold leading-tight mt-0.5" :class="s.clase.value">{{ (loading || error) ? '—' : s.valor }}</p>
      </div>
    </div>

    <div v-if="loading" class="p-5 space-y-3" aria-hidden="true">
      <div v-for="i in 5" :key="i" class="flex items-center gap-3">
        <BaseSkeleton width="1rem" height="1rem" rounded="sm" />
        <div class="flex-1 space-y-2">
          <BaseSkeleton height="0.875rem" width="55%" />
          <BaseSkeleton height="0.75rem" width="35%" />
        </div>
        <BaseSkeleton width="4.5rem" height="1.25rem" />
      </div>
    </div>

    <div v-else-if="error" class="p-5" role="alert">
      <div class="flex flex-col sm:flex-row sm:items-center gap-3 rounded-xl border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/30 px-4 py-3">
        <i class="fa-solid fa-circle-exclamation text-red-500"></i>
        <div class="min-w-0 flex-1">
          <p class="text-sm font-semibold text-red-800 dark:text-red-300">No se pudieron cargar las etiquetas pendientes</p>
          <p class="text-xs text-red-700 dark:text-red-400 mt-1 break-words">{{ error }}</p>
        </div>
        <BaseButton variant="secondary" size="sm" class="self-start sm:self-auto flex-shrink-0" @click="emit('reintentar')">
          <i class="fa-solid fa-arrows-rotate"></i>
          Reintentar
        </BaseButton>
      </div>
    </div>

    <div v-else-if="vacio" class="px-5 py-10 text-center">
      <div class="mx-auto w-12 h-12 rounded-2xl bg-emerald-50 dark:bg-emerald-900/30 text-emerald-500 flex items-center justify-center text-xl">
        <i class="fa-solid fa-circle-check"></i>
      </div>
      <h3 class="mt-3 text-sm font-semibold text-slate-900 dark:text-white">Todo al día</h3>
      <p class="mt-1 text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
        No hay etiquetas pendientes: los precios impresos coinciden con los actuales y no hay ofertas nuevas.
      </p>
      <BaseButton variant="secondary" size="sm" class="mt-4" @click="emit('explorar')">
        <i class="fa-solid fa-list"></i>
        Explorar catálogo
      </BaseButton>
    </div>

    <div v-else class="mt-3 xl:max-h-[640px] xl:overflow-y-auto">
      <template v-for="grupo in grupos" :key="grupo.clave">
        <template v-if="grupo.filas?.length">
          <div class="flex items-center gap-2 px-5 py-2 bg-slate-50 dark:bg-slate-800/60 border-y border-slate-100 dark:border-slate-800 sticky top-0 z-10">
            <span class="text-[11px] font-bold uppercase tracking-wider" :class="tono(grupo.tono).head">{{ grupo.label }}</span>
            <span class="inline-flex items-center justify-center rounded-full px-1.5 py-0.5 text-[10px] font-bold min-w-[20px]" :class="tono(grupo.tono).pill">{{ grupo.filas.length }}</span>
          </div>
          <p v-if="grupo.hint" class="px-5 pt-2 text-[11px] text-slate-500 dark:text-slate-400">{{ grupo.hint }}</p>

          <label
            v-for="f in grupo.filas"
            :key="f.id"
            class="flex items-center gap-3 px-5 py-2.5 border-b border-slate-100 dark:border-slate-800 last:border-0 cursor-pointer transition-colors"
            :class="seleccionados.has(f.id) ? 'bg-brand-50/70 dark:bg-brand-950/25' : 'hover:bg-slate-50 dark:hover:bg-slate-800/40'"
          >
            <input
              type="checkbox"
              class="w-4 h-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500 shrink-0 cursor-pointer"
              :checked="seleccionados.has(f.id)"
              :aria-label="`Seleccionar ${f.nombre}`"
              @change="emit('toggle', f.id)"
            >

            <div class="flex-1 min-w-0">
              <p class="text-sm font-semibold text-slate-900 dark:text-white truncate">{{ f.nombre }}</p>
              <p class="text-xs text-slate-500 dark:text-slate-400 truncate">{{ metaDe(f) }}</p>
              <div class="mt-1.5 flex flex-wrap items-center gap-1.5 sm:hidden">
                <span class="inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-bold" :class="tono(grupo.tono).tag">{{ textoTag(grupo, f) }}</span>
                <span class="text-[11px] font-semibold" :class="(f.stock_actual || 0) <= 0 ? 'text-red-600 dark:text-red-400' : 'text-slate-500 dark:text-slate-400'">
                  {{ (f.stock_actual || 0) <= 0 ? 'Sin stock' : `Stock ${f.stock_actual}` }}
                </span>
              </div>
            </div>

            <div class="hidden sm:block w-[150px] shrink-0">
              <span class="inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-bold" :class="tono(grupo.tono).tag">{{ textoTag(grupo, f) }}</span>
            </div>

            <div class="w-[112px] shrink-0 text-right">
              <span v-if="tienePrecioAnterior(f)" class="block text-[11px] text-slate-500 dark:text-slate-400 line-through font-mono-data whitespace-nowrap">{{ fc(precioAnterior(f)) }}</span>
              <span
                class="block text-sm font-bold font-mono-data whitespace-nowrap"
                :class="esOferta(f) ? 'text-red-700 dark:text-red-300' : 'text-slate-900 dark:text-white'"
              >{{ fc(precioActual(f)) }}</span>
            </div>

            <div class="hidden sm:block w-10 shrink-0 text-right text-xs font-semibold font-mono-data" :class="(f.stock_actual || 0) <= 0 ? 'text-red-600 dark:text-red-400' : 'text-slate-500 dark:text-slate-400'">
              {{ f.stock_actual }}
            </div>
          </label>
        </template>
      </template>
    </div>
  </BaseCard>
</template>
