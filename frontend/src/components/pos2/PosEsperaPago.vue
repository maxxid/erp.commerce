<script setup>
import { computed, ref } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'
import PosSheet from '@/components/pos2/PosSheet.vue'

const props = defineProps({ cobro: { type: Object, required: true } })
const { espera, qrFijo, cancelarEspera, confirmarTransferencia } = props.cobro

const verFijo = ref(false)
const esTransferencia = computed(() => espera.medio === 'qr_interop')
const titulo = computed(() => ({
  mercadopago_qr: 'QR Mercado Pago', mercadopago_pos: 'POS Mercado Pago', qr_interop: 'QR para cualquier billetera',
}[espera.medio] || 'Cobro'))
const fijoEsImagen = computed(() => /^(data:image|https?:)/.test(qrFijo.value))
</script>

<template>
  <PosSheet :model-value="!!espera.estado" :titulo="titulo" bloqueada>
    <div class="px-4 pb-4 text-center space-y-4">
      <div>
        <p class="font-display text-[38px] leading-none font-extrabold font-mono-data text-white drop-shadow-[0_10px_25px_rgba(99,102,241,0.25)]">{{ fc(espera.monto) }}</p>
        <p class="mt-1.5 text-sm text-slate-400">Venta {{ espera.numero }}</p>
      </div>

      <p v-if="espera.estado === 'generando'" class="py-16 text-sm font-medium text-slate-300"><i class="fa-solid fa-circle-notch fa-spin mr-2"></i>Generando el cobro…</p>

      <p v-else-if="espera.estado === 'error'" role="alert" class="px-4 py-4 rounded-2xl border border-red-400/25 bg-red-500/10 text-sm text-red-200">
        {{ espera.error }}<br>Tu carrito sigue armado: podés cobrar con otro medio.
      </p>

      <template v-else>
        <img v-if="espera.qr" :src="espera.qr" alt="Código QR para pagar" class="mx-auto w-full max-w-[260px] rounded-2xl bg-white p-2.5 shadow-xl ring-1 ring-white/10">
        <p class="text-sm text-slate-300">
          {{ esTransferencia
            ? 'El cliente paga con cualquier billetera. Confirmá cuando veas la plata acreditada.'
            : espera.medio === 'mercadopago_pos' ? 'La orden ya está en el dispositivo. El cliente elige cómo pagar.' : 'El cliente lo escanea con la app de Mercado Pago.' }}
        </p>
        <p v-if="espera.cuentaPrueba" role="alert" class="px-4 py-3 rounded-2xl border border-amber-400/25 bg-amber-500/10 text-sm text-amber-200">
          Cuenta de prueba de Mercado Pago: un cliente real ve el importe, pero no puede pagar. Cargá el Access Token de producción en Ajustes.
        </p>
        <p v-if="!esTransferencia" class="text-sm font-semibold text-slate-200" role="status">
          <span class="inline-block w-2 h-2 mr-2 rounded-full bg-amber-400 animate-pulse"></span>{{ espera.estado === 'confirmando' ? 'Verificando si ya pagó…' : 'Esperando el pago' }}
        </p>
        <p v-if="qrFijo && espera.medio === 'mercadopago_qr'" class="text-sm text-slate-400">También puede escanear el QR impreso de la caja.</p>
        <div v-if="qrFijo && espera.medio === 'mercadopago_qr'">
          <button type="button" class="h-11 text-sm font-semibold text-slate-300 transition-colors hover:text-white" @click="verFijo = !verFijo">{{ verFijo ? 'Ocultar' : 'Usar' }} el QR fijo</button>
          <img v-if="verFijo && fijoEsImagen" :src="qrFijo" alt="QR fijo" class="mx-auto w-40 bg-white p-2 rounded-xl">
          <p v-else-if="verFijo" class="text-xs font-mono-data break-all">{{ qrFijo }}</p>
        </div>
        <p v-if="espera.error" role="alert" class="text-sm font-medium text-red-300">{{ espera.error }}</p>
      </template>

      <div class="flex gap-2">
        <button type="button" class="pos-btn-ghost flex-1 h-14 text-sm" :disabled="espera.estado === 'confirmando'" @click="cancelarEspera">Volver al carrito</button>
        <button
          v-if="esTransferencia && ['listo', 'confirmando'].includes(espera.estado)" type="button"
          class="pos-btn-success flex-1 h-14 text-base" :disabled="espera.estado === 'confirmando'" @click="confirmarTransferencia"
        >{{ espera.estado === 'confirmando' ? 'Confirmando…' : 'Ya me pagaron' }}</button>
      </div>
    </div>
  </PosSheet>
</template>
