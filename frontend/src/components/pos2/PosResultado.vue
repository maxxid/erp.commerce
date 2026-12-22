<script setup>
import { nextTick, ref, watch } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'
import PosSheet from '@/components/pos2/PosSheet.vue'

const props = defineProps({ resultado: { type: Object, default: null } })
const emit = defineEmits(['cerrar', 'ticket'])

const seguir = ref(null)
watch(() => props.resultado, async r => {
  if (!r) return
  await nextTick()
  seguir.value?.focus()
})
</script>

<template>
  <PosSheet :model-value="!!resultado" titulo="Venta cobrada" @update:model-value="emit('cerrar')">
    <div v-if="resultado" class="px-4 pb-4 text-center">
      <div class="aro mx-auto mb-3 w-20 h-20 rounded-full flex items-center justify-center text-white" :class="resultado.sinConexion ? 'bg-amber-600' : 'bg-emerald-600'">
        <svg viewBox="0 0 48 48" class="w-12 h-12" fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path class="trazo" d="M12 25l8 8 16-18" /></svg>
      </div>
      <template v-if="resultado.vuelto > 0">
        <p class="text-sm text-slate-500 dark:text-slate-400">Dale de vuelto</p>
        <p class="text-5xl font-bold font-mono-data text-emerald-700 dark:text-emerald-400">{{ fc(resultado.vuelto) }}</p>
        <p class="mt-1 text-sm text-slate-600 dark:text-slate-300">Total <span class="font-mono-data">{{ fc(resultado.ticket.total) }}</span></p>
      </template>
      <p v-else class="text-4xl font-bold font-mono-data text-slate-900 dark:text-white">{{ fc(resultado.ticket.total) }}</p>
      <p class="mt-1 text-sm text-slate-500 dark:text-slate-400">
        {{ resultado.sinConexion ? 'Guardada sin conexión: se sube sola cuando vuelva internet.' : `Venta ${resultado.ticket.numero} · ${resultado.ticket.medio_pago}` }}
      </p>
      <div class="mt-5 flex gap-2">
        <button type="button" class="h-14 px-5 rounded-2xl border border-slate-300 dark:border-slate-600 text-sm font-semibold" @click="emit('ticket', resultado.ticket)"><i class="fa-solid fa-receipt mr-2"></i>Ticket</button>
        <button ref="seguir" type="button" class="flex-1 h-14 rounded-2xl bg-brand-600 text-white text-base font-bold" @click="emit('cerrar')">Nueva venta</button>
      </div>
    </div>
  </PosSheet>
</template>

<style scoped>
.aro { animation: aro 360ms cubic-bezier(0.16, 1, 0.3, 1); }
.trazo { stroke-dasharray: 44; animation: trazo 420ms 160ms ease-out backwards; }
@keyframes aro { from { transform: scale(0.6); } }
@keyframes trazo { from { stroke-dashoffset: 44; } }
</style>
