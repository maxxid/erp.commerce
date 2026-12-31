<script setup>
import { formatCurrency as fc, formatDateShort as fd } from '@/composables/useUtils'
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseInput from '@/components/ui/BaseInput.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseSkeleton from '@/components/ui/BaseSkeleton.vue'
import { getFuenteInfo, nombreFuenteDe, esFuenteExperimental } from './fuentes'

defineProps({
  estado: { type: String, default: 'inicial' },
  resultados: { type: Array, default: () => [] },
  total: { type: Number, default: 0 },
  filtro: { type: String, default: '' },
  error: { type: String, default: '' },
  contexto: { type: String, default: 'comparar' },
  barcode: { type: String, default: '' }
})

const emit = defineEmits(['update:filtro', 'abrir-fuente', 'reintentar', 'limpiar-filtro', 'limpiar'])
</script>

<template>
  <BaseCard padding="none">
    <div class="px-5 py-4 border-b border-slate-100 dark:border-slate-800 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div class="min-w-0">
        <h2 class="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <i class="fa-solid fa-store text-brand-500"></i>
          Precios online
        </h2>
        <p class="text-xs text-slate-500 dark:text-slate-400 mt-1">
          <template v-if="estado === 'resultados' || estado === 'sin-coincidencias'">
            {{ total }} fuente{{ total === 1 ? '' : 's' }} · ordenadas de menor a mayor
          </template>
          <template v-else-if="estado === 'cargando'">
            Consultando las fuentes online. Puede tardar unos segundos.
          </template>
          <template v-else-if="estado === 'sin-fuentes'">
            Sin resultados en las fuentes para este producto
          </template>
          <template v-else-if="estado === 'error'">
            No se pudieron consultar las fuentes
          </template>
          <template v-else-if="estado === 'sin-resultados'">
            Sin resultados en el catálogo ni en las fuentes
          </template>
          <template v-else>
            Supermercados online y precio de referencia
          </template>
        </p>
      </div>
      <div v-if="total > 0 || filtro" class="w-full sm:w-64 flex-shrink-0">
        <BaseInput
          :model-value="filtro"
          placeholder="Filtrar resultados…"
          size="md"
          aria-label="Filtrar resultados de precios online"
          @update:model-value="emit('update:filtro', $event)"
        >
          <template #prefix>
            <i class="fa-solid fa-filter text-slate-400 text-xs"></i>
          </template>
          <template v-if="filtro" #suffix>
            <button
              type="button"
              class="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition-colors"
              aria-label="Limpiar filtro"
              @click="emit('update:filtro', '')"
            >
              <i class="fa-solid fa-xmark"></i>
            </button>
          </template>
        </BaseInput>
      </div>
    </div>

    <div v-if="estado === 'inicial'" class="px-5 py-10 text-center">
      <div class="mx-auto w-12 h-12 rounded-2xl bg-slate-100 dark:bg-slate-800 text-slate-400 flex items-center justify-center text-xl">
        <i class="fa-solid fa-store"></i>
      </div>
      <h3 class="mt-3 text-sm font-semibold text-slate-900 dark:text-white">
        {{ contexto === 'reponer' ? 'Elegí un producto de la lista' : 'Buscá un producto' }}
      </h3>
      <p class="mt-1 text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
        {{ contexto === 'reponer'
          ? 'Tocá un producto con stock bajo para ver sus precios online de hoy y cuánto margen te deja.'
          : 'Escaneá o ingresá un código de barras y presioná Enter para ver los precios online de hoy.' }}
      </p>
    </div>

    <div v-else-if="estado === 'cargando'" class="p-5 space-y-4" aria-hidden="true">
      <div v-for="i in 3" :key="i" class="flex items-start gap-4">
        <BaseSkeleton width="3.5rem" height="3.5rem" rounded="lg" />
        <div class="flex-1 space-y-2">
          <BaseSkeleton height="1rem" width="35%" rounded="full" />
          <BaseSkeleton height="0.875rem" width="70%" />
          <BaseSkeleton height="0.75rem" width="45%" />
        </div>
        <div class="w-24 space-y-2">
          <BaseSkeleton height="1.25rem" width="100%" />
          <BaseSkeleton height="1.75rem" width="100%" rounded="lg" />
        </div>
      </div>
    </div>

    <div v-else-if="estado === 'error'" class="p-5" role="alert">
      <div class="flex flex-col sm:flex-row sm:items-center gap-3 rounded-xl border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/30 px-4 py-3">
        <i class="fa-solid fa-circle-exclamation text-red-500"></i>
        <div class="min-w-0 flex-1">
          <p class="text-sm font-semibold text-red-800 dark:text-red-300">No se pudieron consultar los precios online</p>
          <p v-if="error" class="text-xs text-red-700/90 dark:text-red-400/90 mt-1 break-words">{{ error }}</p>
        </div>
        <BaseButton variant="secondary" size="sm" class="self-start sm:self-auto flex-shrink-0" @click="emit('reintentar')">
          <i class="fa-solid fa-arrows-rotate"></i>
          Reintentar
        </BaseButton>
      </div>
    </div>

    <div v-else-if="estado === 'sin-fuentes'" class="px-5 py-10 text-center">
      <div class="mx-auto w-12 h-12 rounded-2xl bg-slate-100 dark:bg-slate-800 text-slate-400 flex items-center justify-center text-xl">
        <i class="fa-solid fa-globe"></i>
      </div>
      <h3 class="mt-3 text-sm font-semibold text-slate-900 dark:text-white">Hoy no hay precios online para este producto</h3>
      <p class="mt-1 text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
        Las fuentes no devolvieron resultados. Probá de nuevo en unos minutos o compará contra tu costo actual.
      </p>
      <BaseButton variant="secondary" size="sm" class="mt-4" @click="emit('reintentar')">
        <i class="fa-solid fa-arrows-rotate"></i>
        Volver a consultar
      </BaseButton>
    </div>

    <div v-else-if="estado === 'sin-resultados'" class="px-5 py-10 text-center">
      <div class="mx-auto w-12 h-12 rounded-2xl bg-slate-100 dark:bg-slate-800 text-slate-400 flex items-center justify-center text-xl">
        <i class="fa-solid fa-magnifying-glass"></i>
      </div>
      <h3 class="mt-3 text-sm font-semibold text-slate-900 dark:text-white break-words">
        Sin resultados para <span class="font-mono-data">{{ barcode }}</span>
      </h3>
      <p class="mt-1 text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
        No está en tu catálogo ni lo encontramos en las fuentes online.
      </p>
      <div class="mt-4 flex flex-wrap justify-center gap-2">
        <BaseButton variant="secondary" size="sm" @click="emit('reintentar')">
          <i class="fa-solid fa-arrows-rotate"></i>
          Reintentar
        </BaseButton>
        <BaseButton variant="ghost" size="sm" @click="emit('limpiar')">Limpiar búsqueda</BaseButton>
      </div>
    </div>

    <div v-else-if="estado === 'sin-coincidencias'" class="px-5 py-10 text-center">
      <div class="mx-auto w-12 h-12 rounded-2xl bg-slate-100 dark:bg-slate-800 text-slate-400 flex items-center justify-center text-xl">
        <i class="fa-solid fa-filter"></i>
      </div>
      <h3 class="mt-3 text-sm font-semibold text-slate-900 dark:text-white break-words">Ninguna fuente coincide con «{{ filtro }}»</h3>
      <p class="mt-1 text-xs text-slate-500 dark:text-slate-400 max-w-sm mx-auto">
        Probá con otra palabra o limpiá el filtro para ver las {{ total }} fuentes.
      </p>
      <BaseButton variant="secondary" size="sm" class="mt-4" @click="emit('limpiar-filtro')">
        <i class="fa-solid fa-xmark"></i>
        Limpiar filtro
      </BaseButton>
    </div>

    <ul v-else class="divide-y divide-slate-100 dark:divide-slate-800">
      <li
        v-for="(resultado, idx) in resultados"
        :key="`${resultado.fuente}-${idx}`"
        class="p-4 sm:px-5 transition-colors"
        :class="resultado.esMasBajo ? 'bg-emerald-50/60 dark:bg-emerald-950/20' : 'hover:bg-slate-50 dark:hover:bg-slate-800/40'"
      >
        <div class="flex flex-col gap-3 sm:flex-row sm:items-center sm:gap-4">
          <div class="flex items-start gap-3 flex-1 min-w-0">
            <div v-if="resultado.imagen" class="w-14 h-14 rounded-lg overflow-hidden bg-slate-100 dark:bg-slate-800 flex-shrink-0">
              <img :src="resultado.imagen" :alt="resultado.nombre" class="w-full h-full object-cover">
            </div>
            <div v-else class="w-14 h-14 rounded-lg bg-slate-100 dark:bg-slate-800 flex items-center justify-center flex-shrink-0">
              <i class="fa-solid fa-store text-slate-300 dark:text-slate-600"></i>
            </div>

            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-1.5 flex-wrap">
                <BaseBadge :variant="getFuenteInfo(resultado.fuente).variant" size="xs">
                  <i :class="`fa-solid ${getFuenteInfo(resultado.fuente).icon}`"></i>
                  {{ nombreFuenteDe(resultado) }}
                </BaseBadge>
                <BaseBadge v-if="resultado.esMasBajo" variant="success" size="xs">
                  <i class="fa-solid fa-arrow-down text-[9px]"></i>
                  Más barato
                </BaseBadge>
                <BaseBadge v-if="esFuenteExperimental(resultado)" variant="amber" size="xs">
                  <i class="fa-solid fa-triangle-exclamation text-[9px]"></i>
                  Experimental
                </BaseBadge>
              </div>

              <h3 class="mt-1.5 text-sm font-semibold text-slate-900 dark:text-white leading-snug break-words">{{ resultado.nombre }}</h3>
              <p v-if="resultado.marca" class="text-xs text-slate-500 dark:text-slate-400">{{ resultado.marca }}</p>
              <p v-if="esFuenteExperimental(resultado)" class="mt-1 text-xs text-amber-600 dark:text-amber-400 flex items-start gap-1">
                <i class="fa-solid fa-triangle-exclamation mt-0.5"></i>
                El precio puede no corresponder al mismo producto
              </p>

              <div
                v-if="resultado.descuento?.activo && (resultado.descuento.promocion || resultado.descuento.precio_original)"
                class="mt-2 flex items-center gap-x-3 gap-y-1 flex-wrap text-xs"
              >
                <BaseBadge v-if="resultado.descuento.promocion" variant="amber" size="xs">
                  <i class="fa-solid fa-bolt text-[9px]"></i>
                  {{ resultado.descuento.promocion }}
                </BaseBadge>
                <span v-if="resultado.descuento.precio_original" class="text-emerald-700 dark:text-emerald-400 font-medium">
                  Ahorrás {{ fc(resultado.descuento.precio_original - resultado.precio) }}<span v-if="resultado.descuento.vigencia"> · hasta el {{ fd(resultado.descuento.vigencia) }}</span>
                </span>
                <span v-if="resultado.descuento.cantidad_minima" class="text-amber-600 dark:text-amber-400">
                  <i class="fa-solid fa-cart-shopping mr-1"></i>Válido comprando {{ resultado.descuento.cantidad_minima }} o más
                </span>
              </div>
            </div>
          </div>

          <div class="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-end sm:gap-3 flex-shrink-0 sm:pl-2">
            <div class="text-left sm:text-right">
              <div
                v-if="resultado.descuento?.activo && resultado.descuento.precio_original"
                class="text-xs text-slate-500 dark:text-slate-400 line-through font-mono-data"
              >
                {{ fc(resultado.descuento.precio_original) }}
              </div>
              <div
                class="font-mono-data font-bold text-xl leading-none whitespace-nowrap"
                :class="resultado.esMasBajo ? 'text-emerald-700 dark:text-emerald-400' : 'text-slate-900 dark:text-white'"
              >
                {{ fc(resultado.precio) }}
              </div>
              <div v-if="resultado.diferencia_vs_local !== null" class="text-xs mt-1 font-medium whitespace-nowrap">
                <span :class="resultado.diferencia_vs_local >= 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-red-600 dark:text-red-400'">
                  {{ resultado.diferencia_vs_local >= 0 ? '−' : '+' }} {{ fc(Math.abs(resultado.diferencia_vs_local)) }} vs tu precio
                </span>
              </div>
            </div>
            <button
              v-if="resultado.url"
              type="button"
              class="btn-base w-full sm:w-auto sm:min-w-[112px] min-h-[44px] md:min-h-0 px-3 py-1.5 text-xs font-semibold border text-center"
              :class="resultado.esMasBajo
                ? 'border-emerald-300 bg-emerald-50 text-emerald-800 hover:bg-emerald-100 dark:border-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300 dark:hover:bg-emerald-900/40'
                : 'bg-white dark:bg-slate-800 text-slate-700 dark:text-slate-200 border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700 hover:border-slate-300 dark:hover:border-slate-600'"
              :aria-label="`Ver en ${nombreFuenteDe(resultado)} (abre en una pestaña nueva)`"
              @click="emit('abrir-fuente', resultado.url)"
            >
              <i class="fa-solid fa-arrow-up-right-from-square"></i>
              <span>Ver en {{ nombreFuenteDe(resultado) }}</span>
            </button>
          </div>
        </div>
      </li>
    </ul>
  </BaseCard>
</template>
