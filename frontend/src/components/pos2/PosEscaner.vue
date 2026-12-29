<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useBarcodeScanner } from '@/composables/useBarcodeScanner'
import { formatCurrency as fc } from '@/composables/useUtils'
import { useFeedbackPos } from '@/composables/pos/useFeedbackPos'
import { totalNeto } from '@/composables/pos/useCarritoVenta'

const props = defineProps({
  evento: { type: Object, required: true },
  item: { type: Object, default: null },
  pausado: { type: Boolean, default: false },
})
const emit = defineEmits(['codigo', 'cerrar', 'cantidad'])

const MS_REARME = 1500
const { puedeVibrar } = useFeedbackPos()

const {
  scannerOpen, scannerError, videoEl, openScanner, closeCamera,
  codigoPresente, linterna, linternaDisponible, alternarLinterna,
} = useBarcodeScanner({
  rearmeMs: MS_REARME,
  scanInterval: 150,
  onDetect: codigo => {
    if (props.pausado) return
    vista.value = true
    emit('codigo', codigo)
  },
})

const vista = ref(false)
const golpe = ref(0)
const tipo = computed(() => (vista.value ? props.evento.tipo : null))
const enFoco = computed(() => Boolean(codigoPresente.value))

watch(() => props.evento.id, () => {
  vista.value = true
  golpe.value += 1
})

const consigna = computed(() => {
  if (tipo.value === 'buscando') return 'Código nuevo, buscando…'
  if (enFoco.value && tipo.value === 'ok') return 'Listo. Pasá al siguiente'
  if (enFoco.value && tipo.value === 'falta') return 'Leído. Falta el precio'
  return 'Apuntá al código de barras'
})

const COLORES = {
  ok: 'text-emerald-400',
  falta: 'text-amber-400',
  buscando: 'text-sky-400',
}
const colorMarco = computed(() =>
  enFoco.value || tipo.value === 'buscando' ? COLORES[tipo.value] || 'text-white' : 'text-white'
)

onMounted(openScanner)
</script>

<template>
  <section class="relative shrink-0 overflow-hidden bg-slate-950 text-white ring-1 ring-white/10 md:rounded-3xl" aria-label="Escáner de cámara">
    <div v-if="scannerError" class="p-5 flex flex-col items-start gap-3">
      <p class="text-sm font-medium"><i class="fa-solid fa-video-slash mr-2 text-amber-400"></i>{{ scannerError }}</p>
      <div class="flex gap-2">
        <button type="button" class="h-11 px-4 rounded-xl bg-white text-slate-900 text-sm font-semibold" @click="openScanner">Reintentar</button>
        <button type="button" class="pos-btn-ghost h-11 px-4 text-sm" @click="emit('cerrar')">Usar el buscador</button>
      </div>
    </div>

    <template v-else>
      <div class="relative h-[30dvh] min-h-[180px] max-h-[320px]">
        <video ref="videoEl" class="absolute inset-0 w-full h-full object-cover" autoplay muted playsinline></video>
        <div v-if="!scannerOpen" class="absolute inset-0 flex items-center justify-center text-sm text-slate-300">
          <i class="fa-solid fa-circle-notch fa-spin mr-2"></i>Abriendo cámara…
        </div>

        <div class="absolute inset-0 flex items-center justify-center pointer-events-none">
          <div class="marco relative w-[72%] max-w-[300px] h-[56%] transition-colors duration-150" :class="[colorMarco, enFoco ? 'marco-leido' : '']">
            <span v-for="e in 4" :key="e" class="esquina" :class="`esquina-${e}`"></span>
            <span v-if="!enFoco" class="barrido"></span>
          </div>
          <div v-if="golpe && tipo !== 'buscando'" :key="golpe" class="destello absolute inset-0" :class="tipo === 'ok' ? 'bg-emerald-400' : 'bg-amber-400'"></div>
          <div v-if="golpe && tipo === 'ok'" :key="`t${golpe}`" class="tilde absolute w-20 h-20 rounded-full bg-emerald-500 flex items-center justify-center">
            <i class="fa-solid fa-check text-4xl"></i>
          </div>
        </div>

        <div class="absolute top-2 inset-x-2 flex items-center gap-2">
          <p class="flex-1 min-w-0 truncate text-center text-xs font-semibold px-3 py-2 rounded-xl border border-white/10 bg-slate-950/70 backdrop-blur-md" :class="linternaDisponible ? '' : 'ml-[52px]'">{{ consigna }}</p>
          <button
            v-if="linternaDisponible"
            type="button"
            class="w-11 h-11 rounded-xl flex items-center justify-center border border-white/10 backdrop-blur-md transition-colors"
            :class="linterna ? 'bg-amber-300 text-slate-900' : 'bg-slate-950/70'"
            :aria-pressed="linterna"
            aria-label="Linterna"
            @click="alternarLinterna"
          ><i class="fa-solid fa-bolt"></i></button>
          <button type="button" class="w-11 h-11 rounded-xl border border-white/10 bg-slate-950/70 backdrop-blur-md flex items-center justify-center transition-colors hover:bg-slate-900/80" aria-label="Cerrar cámara" @click="closeCamera(); emit('cerrar')">
            <i class="fa-solid fa-xmark"></i>
          </button>
        </div>
      </div>

      <div
        class="flex items-center gap-3 min-h-[68px] px-4 py-2 transition-colors duration-200 border-t border-white/10"
        :class="tipo === 'ok' ? 'bg-gradient-to-r from-emerald-600 to-teal-600' : tipo === 'falta' ? 'bg-gradient-to-r from-amber-600 to-orange-600' : 'bg-slate-900/80'"
        role="status"
        aria-live="assertive"
      >
        <template v-if="tipo === 'ok' && item">
          <div class="flex-1 min-w-0">
            <p class="text-sm font-bold leading-snug line-clamp-2">{{ item.nombre }}</p>
            <p class="text-xs text-emerald-50 font-mono-data">
              {{ fc(totalNeto(item)) }}<span v-if="evento.detalle" class="font-sans"> · {{ evento.detalle }}</span>
            </p>
          </div>
          <div v-if="!item.por_kilo && !item._recarga" class="flex items-center gap-1 shrink-0">
            <button type="button" class="w-11 h-11 rounded-xl bg-white/15 active:bg-white/30 text-lg font-bold" aria-label="Restar uno" @click="emit('cantidad', -1)">−</button>
            <span :key="item.cantidad" class="salto min-w-[2.25rem] text-center text-xl font-bold font-mono-data">{{ item.cantidad }}</span>
            <button type="button" class="w-11 h-11 rounded-xl bg-white/15 active:bg-white/30 text-lg font-bold" aria-label="Sumar uno" @click="emit('cantidad', 1)">+</button>
          </div>
        </template>
        <template v-else-if="tipo && tipo !== 'ok'">
          <i class="text-lg" :class="tipo === 'buscando' ? 'fa-solid fa-circle-notch fa-spin' : 'fa-solid fa-triangle-exclamation'"></i>
          <div class="min-w-0">
            <p class="text-sm font-bold truncate">{{ evento.titulo }}</p>
            <p class="text-xs opacity-90 truncate">{{ evento.detalle }}</p>
          </div>
        </template>
        <p v-else class="text-sm text-slate-300">{{ puedeVibrar ? 'Cada lectura suena, vibra y aparece acá.' : 'Cada lectura suena y aparece acá.' }}</p>
      </div>
    </template>
  </section>
</template>

<style scoped>
.esquina { position: absolute; width: 28px; height: 28px; border: 0 solid currentColor; }
.esquina-1 { top: 0; left: 0; border-top-width: 4px; border-left-width: 4px; border-top-left-radius: 14px; }
.esquina-2 { top: 0; right: 0; border-top-width: 4px; border-right-width: 4px; border-top-right-radius: 14px; }
.esquina-3 { bottom: 0; left: 0; border-bottom-width: 4px; border-left-width: 4px; border-bottom-left-radius: 14px; }
.esquina-4 { bottom: 0; right: 0; border-bottom-width: 4px; border-right-width: 4px; border-bottom-right-radius: 14px; }
.marco { transition: transform 180ms cubic-bezier(0.16, 1, 0.3, 1), color 150ms; }
.marco-leido { transform: scale(0.94); }
.barrido { position: absolute; left: 8%; right: 8%; top: 50%; height: 2px; background: currentColor; opacity: 0.8; animation: barrido 2.2s ease-in-out infinite alternate; }
.destello { opacity: 0; animation: destello 420ms ease-out; }
.tilde { opacity: 0; animation: tilde 700ms cubic-bezier(0.16, 1, 0.3, 1); }
.salto { animation: salto 260ms cubic-bezier(0.16, 1, 0.3, 1); }
@keyframes barrido { from { transform: translateY(-46px); } to { transform: translateY(46px); } }
@keyframes destello { 0% { opacity: 0.55; } 100% { opacity: 0; } }
@keyframes tilde { 0% { opacity: 0; transform: scale(0.5); } 25%, 65% { opacity: 1; transform: scale(1); } 100% { opacity: 0; transform: scale(1.05); } }
@keyframes salto { from { transform: scale(1.5); } to { transform: scale(1); } }
</style>
