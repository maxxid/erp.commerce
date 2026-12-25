<script setup>
import { formatCurrency as fc } from '@/composables/useUtils'

// Barra de abajo en el celular: el total siempre a la vista y el cobro a un toque.
// La usan los dos POS. `pulso` cambia con cada producto que entra y dispara el rebote.
defineProps({
  unidades: { type: Number, default: 0 },
  total: { type: Number, default: 0 },
  ultimo: { type: String, default: '' },
  pulso: { type: Number, default: 0 },
  vacio: { type: Boolean, default: false },
})
defineEmits(['carrito', 'cobrar'])
</script>

<template>
  <footer class="shrink-0 flex items-stretch gap-2 px-3 pt-2 pb-[calc(0.5rem+env(safe-area-inset-bottom))] bg-white dark:bg-slate-900 border-t border-slate-200 dark:border-slate-700">
    <button type="button" data-destino-carrito class="flex-1 min-w-0 h-14 flex items-center gap-3 text-left rounded-2xl" :aria-label="`Ver carrito: ${unidades} productos, ${fc(total)}`" @click="$emit('carrito')">
      <span :key="pulso" class="relative shrink-0 w-12 h-12 rounded-xl flex items-center justify-center" :class="[vacio ? 'bg-slate-100 dark:bg-slate-800 text-slate-400' : 'bg-brand-600 text-white', pulso ? 'rebote' : '']">
        <i class="fa-solid fa-basket-shopping"></i>
        <span v-if="unidades" class="absolute -top-1 -right-1 min-w-[22px] h-[22px] px-1 rounded-full bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-xs font-bold font-mono-data flex items-center justify-center">{{ unidades }}</span>
      </span>
      <span class="min-w-0">
        <span class="block text-lg leading-tight font-bold font-mono-data text-slate-900 dark:text-white truncate">{{ fc(total) }}</span>
        <Transition name="ultima" mode="out-in">
          <span :key="pulso" class="block truncate text-xs text-slate-500 dark:text-slate-400">{{ vacio ? 'Carrito vacío' : ultimo || 'Ver carrito' }}</span>
        </Transition>
      </span>
    </button>
    <button type="button" class="shrink-0 h-14 px-6 rounded-2xl bg-emerald-700 text-white text-base font-bold active:scale-[0.97] transition-transform disabled:bg-slate-200 disabled:text-slate-500 dark:disabled:bg-slate-800" :disabled="vacio" @click="$emit('cobrar')">Cobrar</button>
  </footer>
</template>

<style scoped>
.rebote { animation: rebote 340ms cubic-bezier(0.16, 1, 0.3, 1); }
@keyframes rebote { 0% { transform: scale(1); } 35% { transform: scale(1.16); } 100% { transform: scale(1); } }
.ultima-enter-active, .ultima-leave-active { transition: transform 140ms, opacity 140ms; }
.ultima-enter-from { opacity: 0; transform: translateY(8px); }
.ultima-leave-to { opacity: 0; transform: translateY(-8px); }
</style>
