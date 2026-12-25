<script setup>
// Un tema dentro de una sección de Ajustes. Entre bloques separa una línea.
defineProps({
  titulo: { type: String, default: '' },
  ayuda: { type: String, default: '' },
})
</script>

<template>
  <div class="py-6 first:pt-0 last:pb-0 border-t first:border-t-0 border-slate-200 dark:border-slate-800">
    <h3 v-if="titulo" class="text-sm font-semibold font-sans tracking-normal text-slate-900 dark:text-white">{{ titulo }}</h3>
    <p v-if="ayuda" class="mt-1 max-w-xl text-sm text-slate-600 dark:text-slate-400">{{ ayuda }}</p>
    <div class="max-w-xl space-y-4" :class="titulo || ayuda ? 'mt-4' : ''">
      <slot />
    </div>
  </div>
</template>
