<script setup>
import { computed } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'
import { partesResaltadas, textoOferta } from '@/composables/pos/numeros'

// Una tarjeta de la grilla, armada como etiqueta de góndola: el nombre arriba y
// un riel con el color de la categoría donde va el precio.
const props = defineProps({
  producto: { type: Object, required: true },
  cantidad: { type: Number, default: 0 },
  oferta: { type: Object, default: null },
  palabras: { type: Array, default: () => [] },
  lista: { type: Boolean, default: false },
  // Al buscar se comparan variantes: el nombre va entero, sin recorte.
  completo: { type: Boolean, default: false },
})
const emit = defineEmits(['elegir', 'restar'])

const POCO_STOCK = 5

// Mismo criterio que useCarritoVenta.agregar: lo que se lee acá es lo que se cobra.
const porKilo = computed(() => {
  const p = props.producto
  return p.tipo_venta === 'kilo' || (p.tipo_venta === 'ambos' && Boolean(p.precio_por_kilo))
})
const precio = computed(() =>
  Number((porKilo.value && props.producto.precio_por_kilo) || props.producto.precio_venta) || 0
)
const entero = computed(() => Math.trunc(Math.round(precio.value * 100) / 100).toLocaleString('es-AR'))
const centavos = computed(() => {
  const c = Math.round(precio.value * 100) % 100
  return c ? String(c).padStart(2, '0') : ''
})

const nombre = computed(() => partesResaltadas(props.producto.nombre, props.palabras))

const promo = computed(() => {
  if (!props.oferta || porKilo.value) return ''
  const desde = props.oferta.requiere_cantidad || 2
  const texto = textoOferta(props.oferta)
  return props.oferta.tipo === '2x1' || desde < 2 ? texto : `${texto} llevando ${desde}`
})

const stock = computed(() => {
  const p = props.producto
  if (p.controla_stock === false || p.stock_actual == null) return null
  const quedan = p.stock_actual - (porKilo.value ? 0 : props.cantidad)
  if (quedan > POCO_STOCK) return null
  if (quedan > 0) {
    return { texto: `Quedan ${quedan.toLocaleString('es-AR', { maximumFractionDigits: 2 })}${porKilo.value ? ' kg' : ''}`, falta: false }
  }
  if (!props.cantidad || porKilo.value) return { texto: 'Sin stock', falta: true }
  return quedan < 0 ? { texto: 'Supera el stock', falta: true } : { texto: 'No quedan más', falta: false }
})

const etiqueta = computed(() => [
  `Agregar ${props.producto.nombre}`,
  precio.value ? `${fc(precio.value)}${porKilo.value ? ' el kilo' : ''}` : 'sin precio',
  promo.value,
  stock.value?.texto,
  props.cantidad ? (porKilo.value ? 'en el carrito' : `${props.cantidad} en el carrito`) : '',
].filter(Boolean).join(', '))
</script>

<template>
  <div
    class="producto group relative rounded-2xl border bg-slate-900/60 backdrop-blur-xl"
    :class="[cantidad ? 'en-carrito border-brand-400/70' : 'border-white/10', { 'en-lista': lista }]"
  >
    <button
      type="button" data-producto :aria-label="etiqueta"
      class="w-full h-full flex text-left rounded-[inherit] overflow-hidden" :class="{ 'flex-col': !lista }"
      @click="emit('elegir', producto, $event.currentTarget)"
    >
      <span class="flex-1 min-w-0 px-3 pt-2 pb-1.5" :class="{ 'flex flex-col justify-center md:flex-row md:items-center md:justify-between md:gap-4': lista }">
        <span class="nombre text-[13px] leading-[1.3] font-semibold text-slate-100 break-words" :class="lista || completo ? 'block' : 'line-clamp-2'"><template v-for="(parte, i) in nombre" :key="i"><mark v-if="parte.marca" class="rounded bg-amber-300 px-0.5 text-slate-900">{{ parte.texto }}</mark><template v-else>{{ parte.texto }}</template></template></span>
        <!-- Renglón siempre reservado: si apareciera recién al sumar, correría las tarjetas bajo el dedo. -->
        <span class="mt-0.5 h-4 flex gap-x-2 text-[11px] leading-4 font-semibold whitespace-nowrap" :class="{ 'md:mt-0 md:shrink-0': lista }">
          <span v-if="stock" class="shrink-0" :class="stock.falta ? 'text-rose-300' : 'text-amber-300'">{{ stock.texto }}</span>
          <span v-if="promo" class="truncate text-emerald-300">{{ promo }}</span>
        </span>
      </span>
      <span class="riel shrink-0 px-3 flex items-center" :class="lista ? 'w-[172px] md:w-[200px] min-h-[52px]' : 'h-10'">
        <span v-if="precio" class="precio font-display font-extrabold text-[19px] leading-none whitespace-nowrap">
          <small>$</small>{{ entero }}<sup v-if="centavos">{{ centavos }}</sup><small v-if="porKilo" class="kilo">/kg</small>
        </span>
        <span v-else class="text-[13px] font-semibold opacity-80">Sin precio</span>
        <span v-if="!cantidad" class="mas ml-auto flex h-6 w-6 shrink-0 items-center justify-center rounded-full border border-white/15 bg-white/[0.08] text-[10px] text-slate-200" aria-hidden="true">
          <i class="fa-solid fa-plus"></i>
        </span>
      </span>
    </button>

    <span v-if="cantidad && porKilo" class="absolute right-0 bottom-0 w-11 flex items-center justify-center text-white pointer-events-none" :class="lista ? 'top-0' : 'h-10'">
      <i class="fa-solid fa-check text-sm"></i>
    </span>
    <span v-else-if="cantidad" class="absolute right-0 bottom-0 flex items-center text-white" :class="lista ? 'top-0' : 'h-10'">
      <button
        type="button" class="w-11 h-full flex items-center justify-center rounded-xl active:bg-white/20 md:hover:bg-white/10"
        :aria-label="cantidad <= 1 ? `Quitar ${producto.nombre}` : `Restar uno de ${producto.nombre}`"
        @click="emit('restar', producto)"
      ><i class="text-xs" :class="cantidad <= 1 ? 'fa-solid fa-trash-can' : 'fa-solid fa-minus'"></i></button>
      <span :key="cantidad" class="contador min-w-[1.25rem] pr-3 text-center font-display font-extrabold text-[17px] tabular-nums pointer-events-none">{{ cantidad }}</span>
    </span>
  </div>
</template>

<style scoped>
.producto {
  transition: transform 160ms cubic-bezier(0.16, 1, 0.3, 1), border-color 160ms, box-shadow 200ms;
  box-shadow: 0 10px 24px -18px rgba(0, 0, 0, 0.85), inset 0 1px 0 rgba(255, 255, 255, 0.04);
}
.producto:has([data-producto]:active) { transform: scale(0.96); }
.en-lista:has([data-producto]:active) { transform: scale(0.99); }
.en-carrito {
  box-shadow: 0 0 0 1px rgba(129, 140, 248, 0.35), 0 18px 36px -18px rgba(99, 102, 241, 0.75), inset 0 1px 0 rgba(255, 255, 255, 0.08);
}
.nombre { min-height: 2.6em; }
.en-lista .nombre { min-height: 0; }
.mas { opacity: 0.8; transition: opacity 180ms, transform 180ms, background-color 180ms, border-color 180ms; }

.riel {
  color: #fff;
  background-color: rgba(255, 255, 255, 0.045);
  border-top: 1px solid rgba(255, 255, 255, 0.09);
  transition: background-color 220ms, border-color 220ms, box-shadow 220ms;
}
.en-lista .riel { border-top: 0; border-left: 1px solid rgba(255, 255, 255, 0.09); }
.en-carrito .riel {
  background-image: linear-gradient(135deg, #6366f1 0%, #4f46e5 45%, #7c3aed 100%);
  border-color: transparent;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.22);
}

/* .font-display fija su propio color; acá manda el del riel. */
.precio, .contador { color: inherit; }
.precio { font-variant-numeric: tabular-nums; letter-spacing: -0.02em; }
.precio small { font-size: 0.68em; font-weight: 700; margin-right: 0.2em; }
.precio .kilo { margin: 0 0 0 0.15em; letter-spacing: 0; }
.precio sup { font-size: 0.6em; margin-left: 0.12em; top: -0.55em; }

@media (hover: hover) {
  .producto:not(.en-carrito):hover {
    border-color: rgba(148, 163, 184, 0.28);
    transform: translateY(-2px);
    box-shadow: 0 16px 30px -18px rgba(0, 0, 0, 0.9), 0 0 0 1px rgba(148, 163, 184, 0.12), inset 0 1px 0 rgba(255, 255, 255, 0.06);
  }
  .producto:not(.en-carrito):hover .mas {
    opacity: 1;
    transform: scale(1.05);
    border-color: rgba(129, 140, 248, 0.5);
    background-color: rgba(99, 102, 241, 0.25);
    color: #fff;
  }
  .producto:not(.en-carrito):hover .riel {
    background-color: rgba(255, 255, 255, 0.07);
    border-color: rgba(255, 255, 255, 0.16);
  }
}
.contador { animation: contador 280ms cubic-bezier(0.16, 1, 0.3, 1); }
@keyframes contador { from { transform: scale(1.7); } to { transform: scale(1); } }
@media (prefers-reduced-motion: reduce) {
  .producto, .mas, .riel { transition: none; }
  .producto:not(.en-carrito):hover { transform: none; }
  .contador { animation: none; }
}
</style>
