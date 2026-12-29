<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'
import PosSheet from '@/components/pos2/PosSheet.vue'

const props = defineProps({ resultado: { type: Object, default: null } })
const emit = defineEmits(['cerrar', 'ticket', 'editar'])

const seguir = ref(null)
const puedeCorregir = computed(() => Boolean(props.resultado && !props.resultado.sinConexion && props.resultado.ticket?.venta_id))
watch(() => props.resultado, async r => {
  if (!r) return
  await nextTick()
  seguir.value?.focus()
})
</script>

<template>
  <PosSheet :model-value="!!resultado" titulo="Venta cobrada" @update:model-value="emit('cerrar')">
    <div v-if="resultado" class="px-4 pb-4 text-center">
      <div class="aro mx-auto mb-4 w-20 h-20 rounded-full flex items-center justify-center text-white ring-1 ring-white/20" :class="resultado.sinConexion ? 'bg-gradient-to-br from-amber-400 to-amber-600 shadow-[0_0_44px_-8px_rgba(245,158,11,0.75)]' : 'bg-gradient-to-br from-emerald-400 to-emerald-600 shadow-[0_0_44px_-8px_rgba(16,185,129,0.75)]'">
        <svg viewBox="0 0 48 48" class="w-12 h-12" fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path class="trazo" d="M12 25l8 8 16-18" /></svg>
      </div>
      <template v-if="resultado.vuelto > 0">
        <p class="text-[11px] font-bold uppercase tracking-[0.2em] text-slate-400">Dale de vuelto</p>
        <p class="mt-1 text-5xl font-bold font-mono-data text-emerald-300">{{ fc(resultado.vuelto) }}</p>
        <p class="mt-1 text-sm text-slate-300">Total <span class="font-mono-data">{{ fc(resultado.ticket.total) }}</span></p>
      </template>
      <p v-else class="font-display text-4xl font-extrabold font-mono-data text-white">{{ fc(resultado.ticket.total) }}</p>
      <p class="mt-1 text-sm text-slate-400">
        {{ resultado.sinConexion ? 'Guardada sin conexión: se sube sola cuando vuelva internet.' : `Venta ${resultado.ticket.numero} · ${resultado.ticket.medio_pago}` }}
      </p>
      <div class="mt-5 grid grid-cols-2 gap-2">
        <button type="button" class="h-14 px-5 rounded-2xl border border-white/10 bg-white/[0.05] text-sm font-semibold text-slate-100 transition hover:bg-white/[0.09]" :class="puedeCorregir ? '' : 'col-span-2'" @click="emit('ticket', resultado.ticket)"><i class="fa-solid fa-receipt mr-2 text-slate-400"></i>Ticket</button>
        <button v-if="puedeCorregir" type="button" class="h-14 px-5 rounded-2xl border border-amber-400/30 bg-amber-500/10 text-amber-200 text-sm font-semibold transition hover:bg-amber-500/15" @click="emit('editar')"><i class="fa-solid fa-pen mr-2"></i>Corregir venta</button>
      </div>
      <button ref="seguir" type="button" class="pos-btn-primary mt-2 w-full h-14 text-base" @click="emit('cerrar')">Nueva venta</button>
    </div>
  </PosSheet>
</template>

<style scoped>
.aro { animation: aro 360ms cubic-bezier(0.16, 1, 0.3, 1); }
.trazo { stroke-dasharray: 44; animation: trazo 420ms 160ms ease-out backwards; }
@keyframes aro { from { transform: scale(0.6); } }
@keyframes trazo { from { stroke-dashoffset: 44; } }
</style>
