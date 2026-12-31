<script setup>
import { computed } from 'vue'
import { formatCurrency as fc } from '@/composables/useUtils'

const props = defineProps({
  item: { type: Object, required: true },
  modelo: { type: String, default: 'completa' },
  ofertasAuto: { type: Boolean, default: true },
  tamano: { type: String, default: '70x35' }
})

const mostrarOferta = computed(() => props.item.precioOferta != null && props.ofertasAuto)
const etiquetaStyle = computed(() => props.tamano === '70x35'
  ? { aspectRatio: '70 / 35', maxWidth: '240px' }
  : { aspectRatio: '60 / 40', maxWidth: '220px' })
const descripcion = computed(() => props.item.descripcion || props.item.nombre)
</script>

<template>
  <div
    class="bg-white border border-slate-300 rounded-md p-2 shadow-sm mx-auto select-none overflow-hidden"
    :style="etiquetaStyle"
    aria-hidden="true"
  >
    <template v-if="mostrarOferta">
      <div class="h-full flex flex-col overflow-hidden rounded-[3px] -m-2">
        <div class="bg-red-600 text-white flex items-center justify-between px-2 py-1 shrink-0">
          <span class="text-[11px] font-extrabold tracking-wide leading-none">OFERTA</span>
          <span v-if="item.ofertaTexto" class="text-[9px] font-bold leading-none">{{ item.ofertaTexto }}</span>
        </div>
        <div class="flex-1 flex flex-col items-center justify-center px-2 py-1 min-h-0">
          <div class="text-[7px] text-slate-700 leading-tight line-clamp-1">{{ descripcion }}</div>
          <div class="text-[9px] text-slate-500 line-through leading-none mt-1 font-mono">{{ fc(item.precio) }}<span v-if="item.esKilo">/kg</span></div>
          <div class="mt-1 px-2 py-0.5 rounded bg-yellow-300 text-red-700 text-[16px] font-extrabold leading-none font-mono">
            {{ fc(item.precioOferta) }}<span v-if="item.esKilo" class="text-[9px]">/kg</span>
          </div>
        </div>
      </div>
    </template>

    <template v-else-if="modelo === 'sencilla'">
      <div class="h-full flex flex-col items-center justify-center px-3 py-2 border-2 border-double border-[#1F3A6E] rounded-[2px]">
        <div v-if="item.marca" class="text-[8px] font-bold text-slate-800 leading-none mb-1">{{ item.marca }}</div>
        <div class="text-[16px] font-extrabold text-slate-900 leading-none font-mono">
          {{ fc(item.precio) }}<span v-if="item.esKilo" class="text-[9px] font-bold ml-0.5 font-sans">/kg</span>
        </div>
        <div class="text-[7px] text-slate-700 leading-tight mt-1 text-center line-clamp-3">{{ descripcion }}</div>
      </div>
    </template>

    <template v-else>
      <div class="h-full flex flex-col justify-between">
        <div>
          <div v-if="item.marca" class="text-[9px] font-bold text-slate-800 truncate leading-none">{{ item.marca }}</div>
          <div v-else class="text-[9px] font-bold text-slate-400 leading-none">&nbsp;</div>
          <div class="border-t border-slate-400 my-1"></div>
          <div class="text-[8px] text-slate-700 leading-tight line-clamp-1">{{ descripcion || item.nombre }}</div>
        </div>
        <div v-if="!item.esGrupo" class="flex items-end gap-[1px] h-[16px] my-1 justify-center overflow-hidden">
          <div v-for="i in 40" :key="i" class="bg-slate-800" :style="{ width: (i % 3 === 0 ? '2px' : '1px'), height: (i % 5 === 0 ? '100%' : '80%') }"></div>
        </div>
        <div>
          <div class="flex items-baseline justify-between gap-2">
            <span class="text-[14px] font-extrabold text-slate-900 leading-none font-mono whitespace-nowrap">
              {{ fc(item.precio) }}<span v-if="item.esKilo" class="text-[9px] font-bold ml-0.5 font-sans">/kg</span>
            </span>
            <span class="text-[7px] text-slate-500 whitespace-nowrap">{{ new Date().toLocaleDateString('es-AR') }}</span>
          </div>
          <div v-if="!item.esGrupo" class="text-center text-[7px] font-mono text-slate-600 mt-0.5 truncate">{{ item.codigo }}</div>
        </div>
      </div>
    </template>
  </div>
</template>
