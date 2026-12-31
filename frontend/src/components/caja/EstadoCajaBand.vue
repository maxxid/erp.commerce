<script setup>
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import { formatCurrency as fc } from '@/composables/useUtils'

defineProps({
  abierta: { type: Boolean, default: false },
  total: { type: Number, default: 0 },
  horaInicio: { type: String, default: '' },
  usuario: { type: String, default: '' },
  hace: { type: String, default: '' },
  cargando: { type: Boolean, default: false },
  ocupado: { type: Boolean, default: false }
})

const emit = defineEmits(['abrir', 'cerrar'])
</script>

<template>
  <BaseCard padding="none">
    <div
      class="flex flex-col gap-4 sm:flex-row sm:items-center px-5 py-4"
      :class="abierta
        ? 'bg-gradient-to-r from-emerald-50 to-white dark:from-emerald-950/30 dark:to-slate-900'
        : 'bg-gradient-to-r from-amber-50 to-white dark:from-amber-950/25 dark:to-slate-900'"
    >
      <div class="flex items-start gap-3 min-w-0 flex-1">
        <span
          class="mt-1.5 w-3 h-3 rounded-full flex-shrink-0"
          :class="abierta ? 'bg-emerald-500 ring-4 ring-emerald-500/20' : 'bg-amber-500 ring-4 ring-amber-500/20'"
        ></span>
        <div class="min-w-0">
          <h2 class="font-display text-lg md:text-xl font-bold text-slate-900 dark:text-white">
            {{ abierta ? 'Caja abierta' : 'Caja cerrada' }}
          </h2>
          <p
            v-if="abierta"
            class="text-xs md:text-sm font-medium mt-0.5 text-emerald-800 dark:text-emerald-300"
          >
            <template v-if="horaInicio">
              Desde las {{ horaInicio }}<span v-if="usuario"> · {{ usuario }}</span><span v-if="hace"> · {{ hace }}</span>
            </template>
            <template v-else>Lista para operar</template>
          </p>
          <p v-else class="text-xs md:text-sm font-medium mt-0.5 text-amber-800 dark:text-amber-300">
            Abrila para registrar las operaciones del turno.
          </p>
        </div>
      </div>

      <div
        v-if="abierta"
        class="sm:text-right sm:px-4 sm:border-l border-slate-200/70 dark:border-slate-700/60"
      >
        <p class="text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">Total bajo control</p>
        <p class="font-mono-data text-2xl font-bold text-brand-700 dark:text-brand-300 leading-tight">
          {{ cargando ? '…' : fc(total) }}
        </p>
      </div>

      <div class="flex-shrink-0">
        <BaseButton
          v-if="abierta"
          variant="danger"
          size="md"
          block
          class="sm:w-auto"
          :loading="ocupado"
          :disabled="ocupado"
          @click="emit('cerrar')"
        >
          <i v-if="!ocupado" class="fa-solid fa-lock"></i>
          Cerrar caja
        </BaseButton>
        <BaseButton
          v-else
          variant="primary"
          size="md"
          block
          class="sm:w-auto"
          :loading="ocupado"
          :disabled="ocupado"
          @click="emit('abrir')"
        >
          <i v-if="!ocupado" class="fa-solid fa-lock-open"></i>
          Abrir caja
        </BaseButton>
      </div>
    </div>
  </BaseCard>
</template>
