<script setup>
import { formatCurrency as fc } from '@/composables/useUtils'
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseSkeleton from '@/components/ui/BaseSkeleton.vue'

defineProps({
  rango: { type: String, default: 'mes' },
  rangos: { type: Array, default: () => [] },
  totales: { type: Object, default: null },
  sesiones: { type: Array, default: () => [] },
  loading: { type: Boolean, default: false },
  error: { type: String, default: '' }
})

const emit = defineEmits(['update:rango', 'reintentar'])

const abs = n => Math.abs(Number(n) || 0)

const detalleMedio = s => (Array.isArray(s.por_medio) ? s.por_medio : [])
  .filter(m => Math.abs(Number(m.diferencia) || 0) > 0.01)

function claseSesion(s) {
  return abs(s.diferencia) < 0.01 && !s.repartida
    ? 'border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/40'
    : 'border-amber-200 dark:border-amber-800 bg-amber-50 dark:bg-amber-900/20'
}

function claseDif(n) {
  const v = Number(n) || 0
  if (Math.abs(v) < 0.01) return 'text-slate-500 dark:text-slate-400'
  return v > 0 ? 'text-emerald-700 dark:text-emerald-400' : 'text-red-700 dark:text-red-400'
}
</script>

<template>
  <BaseCard padding="md" class="space-y-3">
    <div class="flex items-start justify-between gap-2 flex-wrap">
      <div class="min-w-0">
        <h2 class="font-display text-base font-bold text-slate-900 dark:text-white">Diferencias de arqueo</h2>
        <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">Lo contado contra lo que el sistema esperaba</p>
      </div>
      <div class="flex gap-1" role="group" aria-label="Rango de diferencias">
        <button
          v-for="r in rangos"
          :key="r.valor"
          type="button"
          :aria-pressed="rango === r.valor"
          class="min-h-[32px] px-2.5 py-1 text-[11px] font-semibold rounded-lg transition-colors"
          :class="rango === r.valor
            ? 'bg-brand-600 text-white'
            : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700'"
          @click="emit('update:rango', r.valor)"
        >
          {{ r.label }}
        </button>
      </div>
    </div>

    <div v-if="loading" class="space-y-2" aria-hidden="true">
      <div class="grid grid-cols-2 gap-2">
        <BaseSkeleton height="3.2rem" rounded="lg" />
        <BaseSkeleton height="3.2rem" rounded="lg" />
        <BaseSkeleton height="3.2rem" rounded="lg" />
        <BaseSkeleton height="3.2rem" rounded="lg" />
      </div>
    </div>

    <div v-else-if="error" role="alert" class="rounded-xl border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/30 px-3 py-2.5 text-xs text-red-800 dark:text-red-300 flex items-center justify-between gap-2">
      <span class="min-w-0 break-words">{{ error }}</span>
      <button type="button" class="font-bold underline flex-shrink-0" @click="emit('reintentar')">Reintentar</button>
    </div>

    <template v-else>
      <div class="grid grid-cols-2 gap-2">
        <div class="rounded-xl border border-emerald-200 dark:border-emerald-900 bg-emerald-50 dark:bg-emerald-950/30 px-3 py-2">
          <p class="text-[11px] font-bold uppercase tracking-wider text-emerald-800 dark:text-emerald-400">Sobrante</p>
          <p class="font-mono-data text-base font-bold text-emerald-900 dark:text-emerald-200 leading-tight">{{ fc(totales?.sobrante || 0) }}</p>
        </div>
        <div class="rounded-xl border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/30 px-3 py-2">
          <p class="text-[11px] font-bold uppercase tracking-wider text-red-800 dark:text-red-400">Faltante</p>
          <p class="font-mono-data text-base font-bold text-red-900 dark:text-red-200 leading-tight">{{ fc(totales?.faltante || 0) }}</p>
        </div>
        <div class="rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50 px-3 py-2">
          <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">Diferencia neta</p>
          <p class="font-mono-data text-base font-bold text-slate-800 dark:text-slate-100 leading-tight">{{ fc(totales?.diferencia || 0) }}</p>
        </div>
        <div class="rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800/50 px-3 py-2">
          <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">Sesiones con diferencia</p>
          <p class="font-mono-data text-base font-bold text-slate-800 dark:text-slate-100 leading-tight">
            {{ totales?.sesiones_con_diferencia || 0 }}<span class="text-xs font-semibold text-slate-500 dark:text-slate-400"> / {{ totales?.sesiones || 0 }}</span>
          </p>
        </div>
      </div>

      <p class="text-[11px] text-slate-500 dark:text-slate-400 leading-snug">
        Un sobrante es plata que entró al cajón sin venta cargada; una diferencia repartida (medios cruzados) no es plata perdida: la venta existe, cargada con otro medio.
      </p>

      <p v-if="!sesiones.length" class="py-3 text-center text-xs text-slate-500 dark:text-slate-400 flex items-center justify-center gap-1.5">
        <i class="fa-solid fa-circle-check text-emerald-500"></i>
        Ningún cierre del período tiene diferencias.
      </p>

      <ul v-else class="space-y-2 max-h-[300px] overflow-y-auto pr-0.5">
        <li v-for="s in sesiones" :key="s.cierre_id" class="rounded-xl border p-2.5" :class="claseSesion(s)">
          <div class="flex items-center justify-between gap-2">
            <div class="flex items-center gap-1.5 flex-wrap text-[11px] min-w-0">
              <span class="font-semibold text-slate-800 dark:text-slate-100">{{ s.fecha_local_str || s.fecha_local }}</span>
              <BaseBadge v-if="s.fue_automatico" variant="warning" size="xs">Automático</BaseBadge>
              <BaseBadge v-if="s.repartida" variant="info" size="xs">Medios cruzados</BaseBadge>
              <BaseBadge v-if="s.conciliado" size="xs">Conciliado</BaseBadge>
            </div>
            <span class="font-mono-data text-xs font-bold whitespace-nowrap" :class="claseDif(s.diferencia)">
              {{ Number(s.diferencia) > 0 ? '+' : '' }}{{ fc(s.diferencia) }}
            </span>
          </div>
          <p class="text-[11px] text-slate-500 dark:text-slate-400 mt-1 font-mono-data">
            Esperado {{ fc(s.esperado) }} · Contado {{ fc(s.contado) }}
          </p>
          <div v-if="detalleMedio(s).length" class="flex flex-wrap gap-1.5 mt-1.5">
            <span
              v-for="m in detalleMedio(s)"
              :key="m.medio_pago"
              class="px-2 py-0.5 text-[11px] rounded font-mono-data font-semibold"
              :class="Number(m.diferencia) > 0
                ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300'
                : 'bg-red-100 text-red-800 dark:bg-red-900/40 dark:text-red-300'"
            >
              {{ m.nombre }}: {{ Number(m.diferencia) > 0 ? '+' : '' }}{{ fc(m.diferencia) }}
            </span>
          </div>
        </li>
      </ul>
    </template>
  </BaseCard>
</template>
