<script setup>
import { computed } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseBadge from '@/components/ui/BaseBadge.vue'
import BaseSkeleton from '@/components/ui/BaseSkeleton.vue'

const props = defineProps({
  abierta: { type: Boolean, default: false },
  filas: { type: Array, default: () => [] },
  cargados: { type: Number, default: 0 },
  diferenciaCargada: { type: Number, default: 0 },
  cargando: { type: Boolean, default: false },
  procesando: { type: Boolean, default: false }
})

const emit = defineEmits(['continuar', 'abrir'])

const totalFilas = computed(() => props.filas.length)
const progreso = computed(() => totalFilas.value ? Math.round((props.cargados / totalFilas.value) * 100) : 0)

function tieneReal(f) {
  return f.montoReal != null && Number(f.montoReal) > 0
}

function diferencia(f) {
  return Number(f.montoReal || 0) - Number(f.esperado || 0)
}

function textoDif(f) {
  if (!tieneReal(f)) return '—'
  const d = diferencia(f)
  if (Math.abs(d) < 0.01) return fc(0)
  return `${d > 0 ? '+' : '−'} ${fc(Math.abs(d))}`
}

function claseDif(f) {
  if (!tieneReal(f)) return 'text-slate-500 dark:text-slate-400'
  return diferencia(f) < 0 ? 'text-red-700 dark:text-red-400' : 'text-emerald-700 dark:text-emerald-400'
}
</script>

<template>
  <BaseCard padding="md" class="space-y-3">
    <div class="flex items-start justify-between gap-2">
      <div class="min-w-0">
        <h2 class="font-display text-base font-bold text-slate-900 dark:text-white">Cierre de caja</h2>
        <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">Lo que llevás cargado del arqueo de este turno</p>
      </div>
      <BaseBadge
        v-if="abierta && totalFilas && !cargando"
        :variant="cargados === totalFilas ? 'success' : 'warning'"
        size="xs"
        class="flex-shrink-0"
      >
        {{ cargados }} de {{ totalFilas }} medios
      </BaseBadge>
    </div>

    <template v-if="abierta">
      <div v-if="cargando" class="space-y-3 py-1" aria-hidden="true">
        <div v-for="i in 4" :key="i" class="flex items-center justify-between gap-3">
          <BaseSkeleton height="0.8rem" width="45%" />
          <BaseSkeleton height="0.8rem" width="30%" />
        </div>
      </div>

      <template v-else-if="totalFilas">
        <div class="h-2 rounded-full bg-slate-100 dark:bg-slate-800 overflow-hidden">
          <div class="h-full rounded-full bg-brand-600 transition-all duration-300" :style="{ width: progreso + '%' }"></div>
        </div>

        <div class="divide-y divide-slate-100 dark:divide-slate-800">
          <div v-for="f in filas" :key="f.valor" class="py-2">
            <div class="flex items-center justify-between gap-2">
              <span class="text-xs font-semibold text-slate-800 dark:text-slate-100 truncate">{{ f.label }}</span>
              <span class="font-mono-data text-xs font-bold whitespace-nowrap" :class="claseDif(f)">{{ textoDif(f) }}</span>
            </div>
            <div class="flex items-center justify-between gap-2 mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
              <span class="font-mono-data whitespace-nowrap">Esperado {{ fc(f.esperado) }}</span>
              <span
                class="font-mono-data whitespace-nowrap"
                :class="tieneReal(f) ? 'font-semibold text-slate-800 dark:text-slate-100' : ''"
              >{{ tieneReal(f) ? `Real ${fc(f.montoReal)}` : 'Sin cargar' }}</span>
            </div>
          </div>
        </div>

        <div class="flex items-center justify-between pt-2 border-t border-slate-100 dark:border-slate-800 text-xs">
          <span class="font-semibold text-slate-700 dark:text-slate-200">Diferencia cargada</span>
          <span class="font-mono-data font-bold" :class="diferenciaCargada < 0 ? 'text-red-700 dark:text-red-400' : 'text-emerald-700 dark:text-emerald-400'">
            {{ diferenciaCargada > 0 ? '+' : '' }}{{ fc(diferenciaCargada) }}
          </span>
        </div>

        <BaseButton variant="primary" block :loading="procesando" @click="emit('continuar')">
          <i v-if="!procesando" class="fa-solid fa-lock"></i>
          {{ cargados > 0 ? 'Continuar cierre' : 'Ir al arqueo y cierre' }}
        </BaseButton>
        <p class="text-[11px] text-slate-500 dark:text-slate-400 text-center">
          Se avisa si hay carritos sin cobrar o medios sin arqueo.
        </p>
      </template>

      <div v-else class="text-center py-3">
        <p class="text-sm text-slate-600 dark:text-slate-300">No hay movimientos para arquear en este turno.</p>
        <BaseButton variant="secondary" size="sm" class="mt-3" :loading="procesando" @click="emit('continuar')">
          <i class="fa-solid fa-lock"></i>
          Cerrar caja igual
        </BaseButton>
      </div>
    </template>

    <template v-else>
      <p class="text-sm text-slate-600 dark:text-slate-300">
        La caja está cerrada. Cuando la abras, acá vas a ver el avance del arqueo del turno.
      </p>
      <BaseButton variant="secondary" block :loading="procesando" @click="emit('abrir')">
        <i v-if="!procesando" class="fa-solid fa-lock-open"></i>
        Abrir caja
      </BaseButton>
    </template>
  </BaseCard>
</template>
