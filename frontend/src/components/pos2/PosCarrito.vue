<script setup>
import { nextTick, ref, watch } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'
import { totalBruto, totalNeto } from '@/composables/pos/useCarritoVenta'
import { formatoPeso, textoOferta } from '@/composables/pos/numeros'

const props = defineProps({
  venta: { type: Object, required: true },
  compacto: { type: Boolean, default: false },
})
const emit = defineEmits(['peso'])

const { items, ultimo, quitado, cambiarCantidad, quitar, deshacerQuitar } = props.venta
const lista = ref(null)

watch(() => ultimo.pulso, async () => {
  await nextTick()
  const fila = lista.value?.querySelector(`[data-linea="${ultimo.uid}"]`)
  if (!fila) return
  fila.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  fila.querySelector('.brillo')?.animate(
    [{ opacity: 0.35 }, { opacity: 0 }],
    { duration: 900, easing: 'ease-out' }
  )
})
</script>

<template>
  <div class="flex-1 min-h-0 flex flex-col">
    <div ref="lista" class="flex-1 min-h-0 overflow-y-auto overscroll-contain">
      <TransitionGroup tag="ul" name="linea" class="relative">
        <li
          v-for="(item, i) in items" :key="item._uid || `${i}-${item.producto_id}`" :data-linea="item._uid"
          class="relative w-full flex items-center gap-3 px-4 border-b border-slate-100 dark:border-slate-800 bg-white dark:bg-slate-900"
          :class="compacto ? 'py-2' : 'py-3'"
        >
          <span class="brillo absolute inset-0 bg-emerald-400 opacity-0 pointer-events-none"></span>
          <div class="flex-1 min-w-0">
            <p class="text-sm font-semibold leading-snug text-slate-900 dark:text-white line-clamp-2">{{ item.nombre }}</p>
            <p class="mt-0.5 flex flex-wrap items-baseline gap-x-2 text-xs text-slate-500 dark:text-slate-400">
              <span class="text-sm font-bold font-mono-data text-slate-900 dark:text-white">{{ fc(totalNeto(item)) }}</span>
              <s v-if="totalNeto(item) < totalBruto(item)" class="font-mono-data">{{ fc(totalBruto(item)) }}</s>
              <span v-else-if="!item.por_kilo && item.cantidad > 1" class="font-mono-data">{{ fc(item.precio_unitario) }} c/u</span>
              <span v-if="item.oferta" class="font-semibold text-emerald-700 dark:text-emerald-400">{{ textoOferta(item.oferta) }}</span>
              <span v-if="item._revision" class="font-semibold text-amber-700 dark:text-amber-400">Supera el stock</span>
            </p>
          </div>

          <button
            v-if="item.por_kilo" type="button"
            class="h-11 px-3 rounded-xl border border-slate-200 dark:border-slate-700 text-sm font-bold font-mono-data whitespace-nowrap"
            :class="item.peso ? '' : 'border-amber-500 text-amber-700 dark:text-amber-400'"
            @click="emit('peso', item)"
          >{{ item.peso ? formatoPeso(item.peso) : 'Falta peso' }}<i class="fa-solid fa-pen text-[10px] ml-2 text-slate-400"></i></button>
          <button v-else-if="item._recarga" type="button" class="paso" aria-label="Quitar recarga" @click="quitar(item)">
            <i class="fa-solid fa-trash-can text-sm"></i>
          </button>
          <div v-else class="flex items-center shrink-0 rounded-xl bg-slate-100 dark:bg-slate-800">
            <button
              type="button" class="paso" :class="item.cantidad <= 1 ? 'text-red-600 dark:text-red-400' : ''"
              :aria-label="item.cantidad <= 1 ? `Quitar ${item.nombre}` : `Restar uno de ${item.nombre}`"
              @click="cambiarCantidad(item, item.cantidad - 1)"
            ><i class="text-sm" :class="item.cantidad <= 1 ? 'fa-solid fa-trash-can' : 'fa-solid fa-minus'"></i></button>
            <input
              :value="item.cantidad" type="text" inputmode="decimal" :aria-label="`Cantidad de ${item.nombre}`"
              class="w-10 h-11 bg-transparent text-center text-[16px] font-bold font-mono-data text-slate-900 dark:text-white rounded-lg"
              @focus="$event.target.select()"
              @keydown.enter="$event.target.blur()"
              @change="cambiarCantidad(item, $event.target.value); $event.target.value = item.cantidad"
            >
            <button type="button" class="paso" :aria-label="`Sumar uno de ${item.nombre}`" @click="cambiarCantidad(item, item.cantidad + 1)">
              <i class="fa-solid fa-plus text-sm"></i>
            </button>
          </div>
          <button
            v-if="item.tipo_venta === 'ambos' && !item.por_kilo" type="button"
            class="paso" :aria-label="`Vender ${item.nombre} por kilo`" @click="emit('peso', item)"
          ><i class="fa-solid fa-scale-balanced text-sm"></i></button>
        </li>
      </TransitionGroup>

      <div v-if="!items.length" class="px-6 py-10 text-center">
        <p class="text-sm font-semibold text-slate-700 dark:text-slate-200">Todavía no hay productos</p>
        <p class="mt-1 text-sm text-slate-500 dark:text-slate-400">Escaneá un código o tocá un producto del catálogo.</p>
      </div>
    </div>

    <Transition name="deshacer">
      <div v-if="quitado" class="shrink-0 m-2 pl-4 pr-1 h-12 rounded-xl bg-slate-900 dark:bg-slate-700 text-white flex items-center gap-2" role="status">
        <p class="flex-1 min-w-0 truncate text-sm">Quitaste {{ quitado.linea.nombre }}</p>
        <button type="button" class="h-10 px-4 rounded-lg text-sm font-bold text-emerald-300" @click="deshacerQuitar">Deshacer</button>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.paso { @apply w-11 h-11 shrink-0 flex items-center justify-center rounded-xl text-slate-600 dark:text-slate-300 active:bg-slate-200 dark:active:bg-slate-700 transition-colors; }
.linea-enter-active, .linea-move { transition: transform 280ms cubic-bezier(0.16, 1, 0.3, 1), opacity 200ms; }
.linea-leave-active { transition: transform 180ms ease-in, opacity 180ms; position: absolute; }
.linea-enter-from { opacity: 0; transform: translateY(-16px); }
.linea-leave-to { opacity: 0; transform: translateX(-30%); }
.deshacer-enter-active, .deshacer-leave-active { transition: transform 200ms cubic-bezier(0.16, 1, 0.3, 1), opacity 200ms; }
.deshacer-enter-from, .deshacer-leave-to { opacity: 0; transform: translateY(12px); }
</style>
