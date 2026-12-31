<script setup>
import { computed, ref } from 'vue'
import { formatCurrency as fc, formatDateShort as fd } from '@/composables/useUtils'
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseSkeleton from '@/components/ui/BaseSkeleton.vue'
import { nombreFuenteDe } from './fuentes'

const props = defineProps({
  analisis: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' }
})

const emit = defineEmits(['reintentar', 'ver-proveedor'])

const tab = ref('proveedores')

const tabs = computed(() => {
  const a = props.analisis
  const proveedores = Array.isArray(a?.proveedores) ? a.proveedores.length : 0
  const historial = Array.isArray(a?.historial) ? a.historial.length : 0
  return [
    { id: 'proveedores', label: 'Proveedores', count: proveedores },
    { id: 'historial', label: 'Historial', count: historial },
    { id: 'resumen', label: 'Resumen', count: null }
  ]
})

const proveedoresOrdenados = computed(() => {
  const lista = Array.isArray(props.analisis?.proveedores) ? props.analisis.proveedores : []
  const mejor = props.analisis?.mejor_oferta_proveedor
  return lista.map(p => ({ ...p, esMejorOferta: mejor !== null && mejor !== undefined && p.costo_actual === mejor }))
})

const historialOrdenado = computed(() => {
  const lista = Array.isArray(props.analisis?.historial) ? props.analisis.historial : []
  const mejorId = props.analisis?.mejor_historico?.compra_id
  return lista.map(h => ({ ...h, esMejorPrecio: mejorId !== null && mejorId !== undefined && h.compra_id === mejorId }))
})

const ahorroHistorico = computed(() => props.analisis?.ahorro_vs_mejor_historico || null)
const margenActual = computed(() => props.analisis?.margen_actual || null)

const tiles = computed(() => {
  const a = props.analisis
  if (!a) return []
  return [
    {
      id: 'ultimo',
      label: 'Último costo pagado',
      value: a.ultimo_costo ? fc(a.ultimo_costo.precio_unitario) : '—',
      sub: a.ultimo_costo ? `${fd(a.ultimo_costo.fecha)} · ${a.ultimo_costo.proveedor_nombre}` : 'Sin compras registradas',
      classes: 'bg-amber-50 dark:bg-amber-950/30 border-amber-200 dark:border-amber-900',
      labelClass: 'text-amber-800 dark:text-amber-400',
      valueClass: 'text-amber-900 dark:text-amber-200',
      subClass: 'text-amber-800 dark:text-amber-400'
    },
    {
      id: 'mejor',
      label: 'Mejor costo histórico',
      value: a.mejor_historico ? fc(a.mejor_historico.precio_unitario) : '—',
      sub: a.mejor_historico ? `${fd(a.mejor_historico.fecha)} · ${a.mejor_historico.proveedor_nombre}` : 'Sin compras registradas',
      classes: 'bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-900',
      labelClass: 'text-emerald-800 dark:text-emerald-400',
      valueClass: 'text-emerald-900 dark:text-emerald-200',
      subClass: 'text-emerald-800 dark:text-emerald-400'
    },
    {
      id: 'oferta',
      label: 'Mejor oferta proveedor',
      value: a.mejor_oferta_proveedor !== null && a.mejor_oferta_proveedor !== undefined ? fc(a.mejor_oferta_proveedor) : '—',
      sub: 'Costo de lista actual',
      classes: 'bg-slate-50 dark:bg-slate-800/50 border-slate-200 dark:border-slate-700',
      labelClass: 'text-slate-600 dark:text-slate-400',
      valueClass: 'text-slate-900 dark:text-white',
      subClass: 'text-slate-600 dark:text-slate-400'
    },
    {
      id: 'online',
      label: 'Mejor precio online',
      value: a.online ? fc(a.online.precio) : '—',
      sub: a.online ? `${nombreFuenteDe(a.online)} hoy` : 'Sin precio online',
      classes: 'bg-blue-50 dark:bg-blue-950/30 border-blue-200 dark:border-blue-900',
      labelClass: 'text-blue-800 dark:text-blue-400',
      valueClass: 'text-blue-900 dark:text-blue-200',
      subClass: 'text-blue-800 dark:text-blue-400'
    }
  ]
})
</script>

<template>
  <BaseCard padding="none">
    <div class="px-5 py-4 border-b border-slate-100 dark:border-slate-800 flex items-start justify-between gap-3">
      <div>
        <h3 class="font-bold text-slate-900 dark:text-white text-base flex items-center gap-2">
          <i class="fa-solid fa-chart-line text-brand-500"></i>
          Análisis de compra
        </h3>
        <p class="text-xs text-slate-500 dark:text-slate-400 mt-1">Lo que realmente pagaste contra lo que hay hoy</p>
      </div>
      <BaseButton
        variant="ghost"
        size="sm"
        :loading="loading"
        aria-label="Actualizar análisis de compra"
        title="Actualizar análisis"
        class="flex-shrink-0"
        @click="emit('reintentar')"
      >
        <i v-if="!loading" class="fa-solid fa-rotate"></i>
      </BaseButton>
    </div>

    <div v-if="loading" class="p-5 space-y-3" aria-hidden="true">
      <BaseSkeleton height="2rem" width="100%" />
      <BaseSkeleton height="1rem" width="80%" />
      <BaseSkeleton height="1rem" width="65%" />
      <BaseSkeleton height="1rem" width="72%" />
    </div>

    <div v-else-if="error && !analisis" class="p-5" role="alert">
      <div class="flex flex-col sm:flex-row sm:items-center gap-3 rounded-xl border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/30 px-4 py-3">
        <i class="fa-solid fa-circle-exclamation text-red-500"></i>
        <div class="min-w-0 flex-1">
          <p class="text-sm font-semibold text-red-800 dark:text-red-300">No se pudo cargar el análisis de compra</p>
          <p class="text-xs text-red-700/90 dark:text-red-400/90 mt-1 break-words">{{ error }}</p>
        </div>
        <BaseButton variant="secondary" size="sm" class="self-start sm:self-auto flex-shrink-0" @click="emit('reintentar')">
          <i class="fa-solid fa-arrows-rotate"></i>
          Reintentar
        </BaseButton>
      </div>
    </div>

    <div v-else-if="!analisis" class="p-5 flex flex-col sm:flex-row sm:items-center gap-3 text-sm text-slate-500 dark:text-slate-400">
      <span>No se pudo cargar el análisis.</span>
      <BaseButton variant="secondary" size="sm" class="self-start" @click="emit('reintentar')">
        <i class="fa-solid fa-arrows-rotate"></i>
        Reintentar
      </BaseButton>
    </div>

    <div v-else class="p-5">
      <div class="flex gap-1 border-b border-slate-200 dark:border-slate-700 -mt-1 mb-4 overflow-x-auto" role="tablist" aria-label="Análisis de compra">
        <button
          v-for="t in tabs"
          :id="`analisis-tab-${t.id}`"
          :key="t.id"
          type="button"
          role="tab"
          :aria-selected="tab === t.id"
          :aria-controls="`analisis-panel-${t.id}`"
          :tabindex="tab === t.id ? 0 : -1"
          class="inline-flex items-center gap-1.5 px-2 sm:px-3 py-2.5 text-[13px] sm:text-sm font-semibold border-b-2 -mb-px whitespace-nowrap transition-colors"
          :class="tab === t.id
            ? 'text-brand-600 dark:text-brand-400 border-brand-600 dark:border-brand-400'
            : 'text-slate-500 dark:text-slate-400 border-transparent hover:text-slate-800 dark:hover:text-slate-200'"
          @click="tab = t.id"
          @keydown.right.prevent="tab = tabs[(tabs.findIndex(x => x.id === tab) + 1) % tabs.length].id"
          @keydown.left.prevent="tab = tabs[(tabs.findIndex(x => x.id === tab) + tabs.length - 1) % tabs.length].id"
        >
          {{ t.label }}
          <span
            v-if="t.count !== null"
            class="inline-flex items-center justify-center rounded-full px-1.5 py-0.5 text-[10px] font-bold min-w-[18px]"
            :class="tab === t.id ? 'bg-brand-50 text-brand-700 dark:bg-brand-900/30 dark:text-brand-300' : 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400'"
          >{{ t.count }}</span>
        </button>
      </div>

      <div v-if="tab === 'proveedores'" id="analisis-panel-proveedores" role="tabpanel" aria-labelledby="analisis-tab-proveedores">
        <p v-if="!proveedoresOrdenados.length" class="text-sm text-slate-500 dark:text-slate-400 py-2">
          Este producto no tiene proveedores cargados.
        </p>
        <template v-else>
          <ul class="sm:hidden -my-2 divide-y divide-slate-100 dark:divide-slate-800">
            <li
              v-for="p in proveedoresOrdenados"
              :key="p.proveedor_id"
              class="py-3 px-2 -mx-2"
              :class="p.esMejorOferta ? 'bg-emerald-50/60 dark:bg-emerald-950/20 rounded-lg' : ''"
            >
              <div class="flex items-start justify-between gap-3">
                <div class="min-w-0">
                  <div class="flex items-center gap-1.5 flex-wrap">
                    <button
                      type="button"
                      class="font-medium text-left text-sm text-slate-900 dark:text-white hover:text-brand-600 dark:hover:text-brand-400 hover:underline"
                      :aria-label="`Ver productos de ${p.nombre}`"
                      @click="emit('ver-proveedor', { id: p.proveedor_id, nombre: p.nombre, es_principal: p.es_principal })"
                    >{{ p.nombre }}</button>
                    <BaseBadge v-if="p.es_principal" variant="warning" size="xs">Principal</BaseBadge>
                    <BaseBadge v-if="p.esMejorOferta" variant="success" size="xs">Mejor</BaseBadge>
                  </div>
                  <p class="text-xs text-slate-500 dark:text-slate-400 mt-1.5">
                    Último pagado:
                    <span class="font-mono-data">{{ p.ultimo_precio_pagado !== null && p.ultimo_precio_pagado !== undefined ? fc(p.ultimo_precio_pagado) : 'Nunca' }}</span>
                    <span v-if="p.ultima_fecha_pago"> · {{ fd(p.ultima_fecha_pago) }}</span>
                  </p>
                  <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">
                    Plazo: {{ p.plazo_entrega_dias !== null && p.plazo_entrega_dias !== undefined ? `${p.plazo_entrega_dias} d` : '—' }}
                  </p>
                </div>
                <div class="text-right shrink-0">
                  <p class="font-mono-data text-base font-bold whitespace-nowrap" :class="p.esMejorOferta ? 'text-emerald-700 dark:text-emerald-400' : 'text-slate-700 dark:text-slate-300'">
                    {{ p.costo_actual !== null && p.costo_actual !== undefined ? fc(p.costo_actual) : '—' }}
                  </p>
                  <p class="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">Costo actual</p>
                </div>
              </div>
            </li>
          </ul>

          <div class="hidden sm:block overflow-x-auto -mx-5 px-5">
            <table class="w-full text-sm">
              <thead>
                <tr class="text-left text-xs text-slate-500 dark:text-slate-400 border-b border-slate-200 dark:border-slate-700">
                  <th class="py-2 pr-3 font-medium">Proveedor</th>
                  <th class="py-2 px-3 font-medium text-right">Costo actual</th>
                  <th class="py-2 px-3 font-medium text-right">Último pagado</th>
                  <th class="py-2 pl-3 font-medium text-right">Plazo</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="p in proveedoresOrdenados"
                  :key="p.proveedor_id"
                  class="border-b border-slate-100 dark:border-slate-800 last:border-0"
                  :class="p.esMejorOferta ? 'bg-emerald-50/60 dark:bg-emerald-950/20' : ''"
                >
                  <td class="py-2 pr-3 text-slate-900 dark:text-white">
                    <div class="flex items-center gap-1.5 flex-wrap">
                      <button
                        type="button"
                        class="font-medium text-left hover:text-brand-600 dark:hover:text-brand-400 hover:underline"
                        :aria-label="`Ver productos de ${p.nombre}`"
                        @click="emit('ver-proveedor', { id: p.proveedor_id, nombre: p.nombre, es_principal: p.es_principal })"
                      >{{ p.nombre }}</button>
                      <BaseBadge v-if="p.es_principal" variant="warning" size="xs">Principal</BaseBadge>
                      <BaseBadge v-if="p.esMejorOferta" variant="success" size="xs">Mejor</BaseBadge>
                    </div>
                  </td>
                  <td class="py-2 px-3 text-right font-mono-data whitespace-nowrap" :class="p.esMejorOferta ? 'text-emerald-700 dark:text-emerald-400 font-bold' : 'text-slate-700 dark:text-slate-300'">
                    {{ p.costo_actual !== null && p.costo_actual !== undefined ? fc(p.costo_actual) : '—' }}
                  </td>
                  <td class="py-2 px-3 text-right font-mono-data text-slate-600 dark:text-slate-400 whitespace-nowrap">
                    {{ p.ultimo_precio_pagado !== null && p.ultimo_precio_pagado !== undefined ? fc(p.ultimo_precio_pagado) : 'Nunca' }}
                    <span v-if="p.ultima_fecha_pago" class="block text-xs text-slate-500 dark:text-slate-400">{{ fd(p.ultima_fecha_pago) }}</span>
                  </td>
                  <td class="py-2 pl-3 text-right text-slate-500 dark:text-slate-400 whitespace-nowrap">
                    {{ p.plazo_entrega_dias !== null && p.plazo_entrega_dias !== undefined ? `${p.plazo_entrega_dias} d` : '—' }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
      </div>

      <div v-else-if="tab === 'historial'" id="analisis-panel-historial" role="tabpanel" aria-labelledby="analisis-tab-historial">
        <p v-if="!historialOrdenado.length" class="text-sm text-slate-500 dark:text-slate-400 py-2">
          Este producto todavía no tiene compras registradas.
        </p>
        <template v-else>
          <ul class="sm:hidden -my-2 divide-y divide-slate-100 dark:divide-slate-800">
            <li
              v-for="h in historialOrdenado"
              :key="h.compra_id"
              class="py-3 px-2 -mx-2"
              :class="h.esMejorPrecio ? 'bg-amber-50/60 dark:bg-amber-950/20 rounded-lg' : ''"
            >
              <div class="flex items-start justify-between gap-3">
                <div class="min-w-0">
                  <p class="text-sm text-slate-700 dark:text-slate-300">
                    {{ fd(h.fecha) }}
                    <BaseBadge v-if="h.esMejorPrecio" variant="warning" size="xs" class="ml-1">Mínimo</BaseBadge>
                  </p>
                  <p class="text-xs text-slate-500 dark:text-slate-400 mt-1 break-words">{{ h.proveedor_nombre }}</p>
                </div>
                <div class="text-right shrink-0">
                  <p class="font-mono-data font-semibold whitespace-nowrap" :class="h.esMejorPrecio ? 'text-amber-700 dark:text-amber-400' : 'text-slate-900 dark:text-white'">
                    {{ fc(h.precio_unitario) }}
                  </p>
                  <p class="text-[11px] text-slate-500 dark:text-slate-400 mt-0.5">Cant. {{ h.cantidad_recibida }}</p>
                </div>
              </div>
            </li>
          </ul>

          <div class="hidden sm:block overflow-x-auto -mx-5 px-5">
            <table class="w-full text-sm">
              <thead>
                <tr class="text-left text-xs text-slate-500 dark:text-slate-400 border-b border-slate-200 dark:border-slate-700">
                  <th class="py-2 pr-3 font-medium">Fecha</th>
                  <th class="py-2 px-3 font-medium">Proveedor</th>
                  <th class="py-2 px-3 font-medium text-right">Cant.</th>
                  <th class="py-2 pl-3 font-medium text-right">Precio unit.</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="h in historialOrdenado"
                  :key="h.compra_id"
                  class="border-b border-slate-100 dark:border-slate-800 last:border-0"
                  :class="h.esMejorPrecio ? 'bg-amber-50/60 dark:bg-amber-950/20' : ''"
                >
                  <td class="py-2 pr-3 text-slate-700 dark:text-slate-300 whitespace-nowrap">
                    {{ fd(h.fecha) }}
                    <BaseBadge v-if="h.esMejorPrecio" variant="warning" size="xs" class="ml-1">Mínimo</BaseBadge>
                  </td>
                  <td class="py-2 px-3 text-slate-900 dark:text-white">{{ h.proveedor_nombre }}</td>
                  <td class="py-2 px-3 text-right font-mono-data text-slate-600 dark:text-slate-400">{{ h.cantidad_recibida }}</td>
                  <td class="py-2 pl-3 text-right font-mono-data font-semibold whitespace-nowrap" :class="h.esMejorPrecio ? 'text-amber-700 dark:text-amber-400' : 'text-slate-900 dark:text-white'">
                    {{ fc(h.precio_unitario) }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>
        <p class="text-xs text-slate-500 dark:text-slate-400 pt-3 mt-3 border-t border-slate-100 dark:border-slate-800">
          Las compras anuladas quedan excluidas del historial.
        </p>
      </div>

      <div v-else id="analisis-panel-resumen" role="tabpanel" aria-labelledby="analisis-tab-resumen" class="space-y-4">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div v-for="tile in tiles" :key="tile.id" class="p-3.5 rounded-xl border" :class="tile.classes">
            <p class="text-xs font-medium" :class="tile.labelClass">{{ tile.label }}</p>
            <p class="font-mono-data font-bold text-base mt-1" :class="tile.valueClass">{{ tile.value }}</p>
            <p class="text-xs mt-0.5 truncate" :class="tile.subClass">{{ tile.sub }}</p>
          </div>
        </div>

        <div
          v-if="ahorroHistorico"
          class="flex items-start gap-2.5 p-3.5 rounded-xl text-sm leading-snug"
          :class="ahorroHistorico.conviene_online
            ? 'bg-emerald-50 dark:bg-emerald-950/30 text-emerald-800 dark:text-emerald-300'
            : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'"
        >
          <i class="fa-solid mt-0.5" :class="ahorroHistorico.conviene_online ? 'fa-circle-check' : 'fa-circle-info'"></i>
          <p v-if="ahorroHistorico.conviene_online">
            Comprar hoy online sale <strong class="font-mono-data">{{ fc(ahorroHistorico.diferencia) }}</strong> menos que tu mejor compra histórica ({{ ahorroHistorico.porcentaje }}% menos).
          </p>
          <p v-else>
            Hoy ningún canal online le gana a tu mejor compra histórica por <strong class="font-mono-data">{{ fc(Math.abs(ahorroHistorico.diferencia)) }}</strong>.
          </p>
        </div>

        <div v-if="margenActual" class="flex items-start gap-2.5 p-3.5 rounded-xl text-sm leading-snug bg-slate-50 dark:bg-slate-800/50 text-slate-700 dark:text-slate-300">
          <i class="fa-solid fa-calculator mt-0.5"></i>
          <p>
            Vendiendo a <strong class="font-mono-data">{{ fc(margenActual.precio_venta) }}</strong> y comprando al precio online más bajo te quedan
            <strong class="font-mono-data" :class="margenActual.positivo ? 'text-emerald-700 dark:text-emerald-400' : 'text-red-600 dark:text-red-400'">{{ fc(margenActual.utilidad) }}</strong>
            por unidad ({{ margenActual.porcentaje }}%).
          </p>
        </div>
      </div>
    </div>
  </BaseCard>
</template>
