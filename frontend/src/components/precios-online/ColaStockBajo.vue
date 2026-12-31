<script setup>
import { computed } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseInput from '@/components/ui/BaseInput.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseSkeleton from '@/components/ui/BaseSkeleton.vue'

const props = defineProps({
  productos: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  filtro: { type: String, default: '' },
  seleccionadoId: { type: [Number, String], default: null },
  error: { type: String, default: '' }
})

const emit = defineEmits(['update:filtro', 'seleccionar', 'recargar'])

const filtrados = computed(() => {
  const q = props.filtro.trim().toLowerCase()
  if (!q) return props.productos
  return props.productos.filter(p =>
    (p.nombre || '').toLowerCase().includes(q) ||
    (p.marca || '').toLowerCase().includes(q) ||
    (p.codigo_barras || '').toLowerCase().includes(q)
  )
})

const textoConteo = computed(() => {
  if (props.loading) return 'Buscando productos…'
  const total = props.productos.length
  if (props.filtro.trim() && total) return `${filtrados.value.length} de ${total} producto(s)`
  return `${total} producto(s) necesitan reposición`
})
</script>

<template>
  <BaseCard padding="none">
    <div class="p-5 border-b border-slate-100 dark:border-slate-800 space-y-3">
      <div class="flex items-start justify-between gap-3">
        <div class="min-w-0">
          <h2 class="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <i class="fa-solid fa-triangle-exclamation text-amber-500"></i>
            Reponer stock bajo
          </h2>
          <p class="text-xs text-slate-500 dark:text-slate-400 mt-1">{{ textoConteo }}</p>
        </div>
        <BaseButton
          variant="ghost"
          size="sm"
          :loading="loading"
          aria-label="Actualizar productos con stock bajo"
          title="Actualizar lista"
          class="flex-shrink-0"
          @click="emit('recargar')"
        >
          <i v-if="!loading" class="fa-solid fa-rotate"></i>
        </BaseButton>
      </div>

      <BaseInput
        v-if="!loading && !error && productos.length"
        :model-value="filtro"
        placeholder="Filtrar productos…"
        size="md"
        aria-label="Filtrar productos con stock bajo"
        @update:model-value="emit('update:filtro', $event)"
      >
        <template #prefix>
          <i class="fa-solid fa-filter text-slate-400 text-xs"></i>
        </template>
        <template v-if="filtro" #suffix>
          <button
            type="button"
            class="text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 transition-colors"
            aria-label="Limpiar filtro de productos"
            @click="emit('update:filtro', '')"
          >
            <i class="fa-solid fa-xmark"></i>
          </button>
        </template>
      </BaseInput>
    </div>

    <div v-if="loading" class="p-5 space-y-3" aria-hidden="true">
      <div v-for="i in 4" :key="i" class="flex items-center gap-3">
        <BaseSkeleton width="2.5rem" height="2.5rem" rounded="lg" />
        <div class="flex-1 space-y-2">
          <BaseSkeleton height="0.875rem" width="60%" />
          <BaseSkeleton height="0.75rem" width="35%" />
        </div>
        <BaseSkeleton width="4rem" height="1.5rem" rounded="full" />
      </div>
    </div>

    <div v-else-if="error" class="p-5" role="alert">
      <div class="flex flex-col sm:flex-row sm:items-center gap-3 rounded-xl border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/30 px-4 py-3">
        <i class="fa-solid fa-circle-exclamation text-red-500"></i>
        <div class="min-w-0 flex-1">
          <p class="text-sm font-semibold text-red-800 dark:text-red-300">No se pudo cargar el stock bajo</p>
          <p class="text-xs text-red-700/90 dark:text-red-400/90 mt-1 break-words">{{ error }}</p>
        </div>
        <BaseButton variant="secondary" size="sm" class="self-start sm:self-auto flex-shrink-0" @click="emit('recargar')">
          <i class="fa-solid fa-arrows-rotate"></i>
          Reintentar
        </BaseButton>
      </div>
    </div>

    <div v-else-if="!productos.length" class="px-5 py-10 text-center">
      <div class="mx-auto w-12 h-12 rounded-2xl bg-emerald-50 dark:bg-emerald-900/30 text-emerald-500 flex items-center justify-center text-xl">
        <i class="fa-solid fa-circle-check"></i>
      </div>
      <h3 class="mt-3 text-sm font-semibold text-slate-900 dark:text-white">Todos los productos tienen stock suficiente</h3>
      <p class="mt-1 text-xs text-slate-500 dark:text-slate-400">No hay productos en o por debajo del stock mínimo.</p>
    </div>

    <div v-else-if="!filtrados.length" class="px-5 py-10 text-center">
      <div class="mx-auto w-12 h-12 rounded-2xl bg-slate-100 dark:bg-slate-800 text-slate-400 flex items-center justify-center text-xl">
        <i class="fa-solid fa-filter"></i>
      </div>
      <h3 class="mt-3 text-sm font-semibold text-slate-900 dark:text-white break-words">Ningún producto coincide con «{{ filtro }}»</h3>
      <p class="mt-1 text-xs text-slate-500 dark:text-slate-400">Probá con otro nombre, marca o código.</p>
      <BaseButton variant="secondary" size="sm" class="mt-4" @click="emit('update:filtro', '')">
        <i class="fa-solid fa-xmark"></i>
        Limpiar filtro
      </BaseButton>
    </div>

    <ul v-else class="max-h-[600px] overflow-y-auto divide-y divide-slate-100 dark:divide-slate-800">
      <li v-for="producto in filtrados" :key="producto.id">
        <button
          type="button"
          class="w-full text-left p-4 flex items-center gap-3 transition-colors"
          :class="seleccionadoId === producto.id
            ? 'bg-brand-50 dark:bg-brand-900/20'
            : 'hover:bg-slate-50 dark:hover:bg-slate-800/50'"
          :aria-pressed="seleccionadoId === producto.id"
          :aria-label="`Ver precios online de ${producto.nombre}`"
          @click="emit('seleccionar', producto)"
        >
          <div v-if="producto.imagen_url" class="w-10 h-10 rounded-lg overflow-hidden bg-slate-100 dark:bg-slate-800 flex-shrink-0">
            <img :src="producto.imagen_url" :alt="producto.nombre" class="w-full h-full object-cover">
          </div>
          <div v-else class="w-10 h-10 rounded-lg bg-slate-100 dark:bg-slate-800 flex items-center justify-center flex-shrink-0">
            <i class="fa-solid fa-box text-slate-400 text-sm"></i>
          </div>

          <div class="flex-1 min-w-0">
            <p class="text-sm font-semibold text-slate-900 dark:text-white truncate">{{ producto.nombre }}</p>
            <p class="text-xs text-slate-500 dark:text-slate-400 truncate">
              <span v-if="producto.marca">{{ producto.marca }} · </span><span class="font-mono-data">{{ producto.codigo_barras }}</span>
            </p>
          </div>

          <div class="text-right flex-shrink-0">
            <BaseBadge :variant="producto.stock_actual === 0 ? 'danger' : 'warning'" size="sm">
              {{ producto.stock_actual }} / {{ producto.stock_minimo }}
            </BaseBadge>
            <p class="font-mono-data font-bold text-sm text-slate-900 dark:text-white mt-1">{{ fc(producto.precio_venta) }}</p>
          </div>

          <i class="fa-solid fa-chevron-right text-xs text-slate-300 dark:text-slate-600 flex-shrink-0"></i>
        </button>
      </li>
    </ul>
  </BaseCard>
</template>
