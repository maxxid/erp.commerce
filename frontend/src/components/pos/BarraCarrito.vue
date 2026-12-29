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
  premium: { type: Boolean, default: false },
})
defineEmits(['carrito', 'cobrar'])
</script>

<template>
  <footer
    class="shrink-0 flex items-stretch gap-2 px-3 pt-2 pb-[calc(0.5rem+env(safe-area-inset-bottom))] border-t"
    :class="premium
      ? 'bg-slate-900/85 backdrop-blur-2xl border-white/10 shadow-[0_-18px_40px_-25px_rgba(0,0,0,0.9)]'
      : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-700'"
  >
    <button type="button" data-destino-carrito class="flex-1 min-w-0 h-14 flex items-center gap-3 text-left rounded-2xl" :aria-label="`Ver carrito: ${unidades} productos, ${fc(total)}`" @click="$emit('carrito')">
      <span
        :key="pulso"
        class="relative shrink-0 w-12 h-12 rounded-xl flex items-center justify-center"
        :class="[
          vacio
            ? (premium ? 'bg-white/[0.06] border border-white/10 text-slate-400' : 'bg-slate-100 dark:bg-slate-800 text-slate-400')
            : (premium ? 'bg-gradient-to-br from-brand-500 to-violet-600 text-white shadow-[0_10px_24px_-10px_rgba(99,102,241,0.9)]' : 'bg-brand-600 text-white'),
          pulso ? 'rebote' : '',
        ]"
      >
        <i class="fa-solid fa-basket-shopping"></i>
        <span
          v-if="unidades"
          class="absolute -top-1 -right-1 min-w-[22px] h-[22px] px-1 rounded-full text-xs font-bold font-mono-data flex items-center justify-center"
          :class="premium ? 'bg-white text-slate-900 shadow' : 'bg-slate-900 dark:bg-white text-white dark:text-slate-900'"
        >{{ unidades }}</span>
      </span>
      <span class="min-w-0">
        <span class="block text-lg leading-tight font-bold font-mono-data truncate" :class="premium ? 'text-white' : 'text-slate-900 dark:text-white'">{{ fc(total) }}</span>
        <Transition name="ultima" mode="out-in">
          <span :key="pulso" class="block truncate text-xs" :class="premium ? 'text-slate-400' : 'text-slate-500 dark:text-slate-400'">{{ vacio ? 'Carrito vacío' : ultimo || 'Ver carrito' }}</span>
        </Transition>
      </span>
    </button>
    <button
      type="button"
      class="shrink-0 h-14 px-6 text-base"
      :class="premium
        ? 'pos-btn-success'
        : 'rounded-2xl bg-emerald-700 text-white font-bold active:scale-[0.97] transition-transform disabled:bg-slate-200 disabled:text-slate-500 dark:disabled:bg-slate-800'"
      :disabled="vacio"
      @click="$emit('cobrar')"
    >Cobrar</button>
  </footer>
</template>

<style scoped>
.rebote { animation: rebote 340ms cubic-bezier(0.16, 1, 0.3, 1); }
@keyframes rebote { 0% { transform: scale(1); } 35% { transform: scale(1.16); } 100% { transform: scale(1); } }
.ultima-enter-active, .ultima-leave-active { transition: transform 140ms, opacity 140ms; }
.ultima-enter-from { opacity: 0; transform: translateY(8px); }
.ultima-leave-to { opacity: 0; transform: translateY(-8px); }
</style>
