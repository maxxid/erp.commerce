<script setup>
import BaseCard from '@/components/ui/BaseCard.vue'
import BaseButton from '@/components/ui/BaseButton.vue'
import BaseToggle from '@/components/ui/BaseToggle.vue'
import EtiquetaPreview from './EtiquetaPreview.vue'

const props = defineProps({
  tamano: { type: String, default: '70x35' },
  modelo: { type: String, default: 'completa' },
  borderless: { type: Boolean, default: false },
  ofertasAuto: { type: Boolean, default: true },
  preview: { type: Object, default: null },
  cantidad: { type: Number, default: 0 },
  generando: { type: Boolean, default: false },
  marcando: { type: Boolean, default: false },
  textoMarcar: { type: String, default: 'Marcar impreso' }
})

const emit = defineEmits(['update:tamano', 'update:modelo', 'update:borderless', 'update:ofertasAuto', 'imprimir', 'marcar'])

const tamanos = [
  { v: '70x35', l: '70 × 35 mm' },
  { v: '60x40', l: '60 × 40 mm' }
]

const porHoja = (valor) => {
  if (valor === '70x35') return props.borderless ? 24 : 20
  return 20
}

const modelos = [
  { v: 'completa', l: 'Completa', s: 'marca + código' },
  { v: 'sencilla', l: 'Sencilla', s: 'precio grande' }
]
</script>

<template>
  <BaseCard padding="lg" class="space-y-4">
    <div>
      <h2 class="font-display text-base font-bold text-slate-900 dark:text-white">Impresión</h2>
      <p class="text-xs text-slate-500 dark:text-slate-400 mt-0.5">Formato, modelo y vista previa de la etiqueta</p>
    </div>

    <div>
      <p class="text-[10px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5">Tamaño</p>
      <div class="grid grid-cols-2 gap-2">
        <button
          v-for="opt in tamanos"
          :key="opt.v"
          type="button"
          :aria-pressed="tamano === opt.v"
          class="rounded-xl border px-2.5 py-2.5 text-center transition-all duration-200"
          :class="tamano === opt.v
            ? 'border-brand-500 bg-brand-50 dark:bg-brand-950/30 ring-1 ring-brand-500'
            : 'border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600'"
          @click="emit('update:tamano', opt.v)"
        >
          <span class="block text-xs font-bold" :class="tamano === opt.v ? 'text-brand-700 dark:text-brand-300' : 'text-slate-700 dark:text-slate-300'">{{ opt.l }}</span>
          <span class="block text-[11px] mt-0.5" :class="tamano === opt.v ? 'text-brand-700/80 dark:text-brand-400' : 'text-slate-500 dark:text-slate-400'">{{ porHoja(opt.v) }} por hoja</span>
        </button>
      </div>
    </div>

    <div>
      <p class="text-[10px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-1.5">Modelo</p>
      <div class="grid grid-cols-2 gap-2">
        <button
          v-for="opt in modelos"
          :key="opt.v"
          type="button"
          :aria-pressed="modelo === opt.v"
          class="rounded-xl border px-2.5 py-2.5 text-center transition-all duration-200"
          :class="modelo === opt.v
            ? 'border-brand-500 bg-brand-50 dark:bg-brand-950/30 ring-1 ring-brand-500'
            : 'border-slate-200 dark:border-slate-700 hover:border-slate-300 dark:hover:border-slate-600'"
          @click="emit('update:modelo', opt.v)"
        >
          <span class="block text-xs font-bold" :class="modelo === opt.v ? 'text-brand-700 dark:text-brand-300' : 'text-slate-700 dark:text-slate-300'">{{ opt.l }}</span>
          <span class="block text-[11px] mt-0.5" :class="modelo === opt.v ? 'text-brand-700/80 dark:text-brand-400' : 'text-slate-500 dark:text-slate-400'">{{ opt.s }}</span>
        </button>
      </div>
    </div>

    <div class="rounded-xl border border-slate-200 dark:border-slate-700 p-3">
      <BaseToggle
        :model-value="ofertasAuto"
        size="sm"
        label="Ofertas con formato propio"
        description="Banner OFERTA + precio anterior tachado"
        @update:model-value="emit('update:ofertasAuto', $event)"
      />
    </div>

    <label class="flex items-center gap-2.5 cursor-pointer">
      <input
        type="checkbox"
        class="w-4 h-4 rounded border-slate-300 text-brand-600 focus:ring-brand-500"
        :checked="borderless"
        @change="emit('update:borderless', $event.target.checked)"
      >
      <span class="text-xs text-slate-600 dark:text-slate-300">Sin bordes (A4 completo)</span>
    </label>

    <div v-if="preview" class="pt-3 border-t border-slate-100 dark:border-slate-800">
      <p class="text-[10px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2">
        Vista previa · <span class="normal-case tracking-normal font-semibold text-slate-600 dark:text-slate-300">{{ preview.nombre }}</span>
      </p>
      <EtiquetaPreview :item="preview" :modelo="modelo" :ofertas-auto="ofertasAuto" :tamano="tamano" />
      <p v-if="preview.precioOferta != null && !ofertasAuto" class="text-[11px] text-slate-500 dark:text-slate-400 mt-2 text-center">
        Se imprime como {{ modelo === 'sencilla' ? 'sencilla' : 'completa' }}: activá "Ofertas con formato propio" para usar la etiqueta de oferta.
      </p>
    </div>
    <div v-else class="pt-3 border-t border-slate-100 dark:border-slate-800 text-center text-xs text-slate-500 dark:text-slate-400 py-3">
      Sin etiquetas para previsualizar
    </div>

    <div class="space-y-2 pt-1">
      <BaseButton variant="primary" block class="min-h-[46px]" :loading="generando" :disabled="!cantidad" @click="emit('imprimir')">
        <i v-if="!generando" class="fa-solid fa-print"></i>
        Imprimir {{ cantidad }} etiqueta{{ cantidad === 1 ? '' : 's' }}
      </BaseButton>
      <BaseButton variant="secondary" block :loading="marcando" :disabled="!cantidad" @click="emit('marcar')">
        <i v-if="!marcando" class="fa-solid fa-check"></i>
        {{ textoMarcar }}
      </BaseButton>
    </div>
  </BaseCard>
</template>
