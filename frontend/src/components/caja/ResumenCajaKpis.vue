<script setup>
import { formatCurrency as fc } from '@/composables/useUtils'
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseSkeleton from '@/components/ui/BaseSkeleton.vue'

defineProps({
  cajon: { type: Number, default: 0 },
  cuentasTotal: { type: Number, default: 0 },
  cuentasTexto: { type: String, default: '' },
  ingresos: { type: Number, default: 0 },
  egresos: { type: Number, default: 0 },
  nIngresos: { type: Number, default: 0 },
  nEgresos: { type: Number, default: 0 },
  loadingResumen: { type: Boolean, default: false },
  loadingMovimientos: { type: Boolean, default: false }
})
</script>

<template>
  <div class="grid grid-cols-2 lg:grid-cols-4 gap-3 md:gap-4">
    <BaseCard padding="sm">
      <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
        <i class="fa-solid fa-vault text-brand-500"></i>
        Cajón (efectivo)
      </p>
      <BaseSkeleton v-if="loadingResumen" height="1.6rem" width="70%" class="mt-1.5" />
      <p v-else class="font-mono-data text-lg sm:text-2xl font-bold text-brand-700 dark:text-brand-300 mt-1 leading-tight whitespace-nowrap">{{ fc(cajon) }}</p>
      <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">esperado del turno</p>
    </BaseCard>

    <BaseCard padding="sm">
      <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
        <i class="fa-solid fa-credit-card text-blue-600"></i>
        Cuentas digitales
      </p>
      <BaseSkeleton v-if="loadingResumen" height="1.6rem" width="70%" class="mt-1.5" />
      <p v-else class="font-mono-data text-lg sm:text-2xl font-bold text-blue-700 dark:text-blue-300 mt-1 leading-tight whitespace-nowrap">{{ fc(cuentasTotal) }}</p>
      <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5 truncate" :title="cuentasTexto || 'Sin saldos en cuentas digitales'">
        {{ cuentasTexto || 'Sin saldos en cuentas digitales' }}
      </p>
    </BaseCard>

    <BaseCard padding="sm">
      <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
        <i class="fa-solid fa-arrow-down text-emerald-600"></i>
        Ingresos del día
      </p>
      <BaseSkeleton v-if="loadingMovimientos" height="1.6rem" width="70%" class="mt-1.5" />
      <p v-else class="font-mono-data text-lg sm:text-2xl font-bold text-emerald-700 dark:text-emerald-400 mt-1 leading-tight whitespace-nowrap">{{ fc(ingresos) }}</p>
      <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{{ nIngresos }} movimiento{{ nIngresos === 1 ? '' : 's' }}</p>
    </BaseCard>

    <BaseCard padding="sm">
      <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
        <i class="fa-solid fa-arrow-up text-red-600"></i>
        Egresos del día
      </p>
      <BaseSkeleton v-if="loadingMovimientos" height="1.6rem" width="70%" class="mt-1.5" />
      <p v-else class="font-mono-data text-lg sm:text-2xl font-bold text-red-700 dark:text-red-400 mt-1 leading-tight whitespace-nowrap">{{ fc(egresos) }}</p>
      <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">{{ nEgresos }} movimiento{{ nEgresos === 1 ? '' : 's' }}</p>
    </BaseCard>
  </div>
</template>
