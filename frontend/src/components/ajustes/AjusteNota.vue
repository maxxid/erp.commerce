<script setup>
// Aclaración dentro de un ajuste. `aviso` cuando hay un riesgo si no se lee.
defineProps({ tipo: { type: String, default: 'info' } }) // info | aviso
</script>

<template>
  <div
    class="flex gap-2.5 rounded-lg px-3 py-2.5 text-sm"
    :class="tipo === 'aviso'
      ? 'bg-amber-50 dark:bg-amber-900/20 text-amber-900 dark:text-amber-200'
      : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'"
  >
    <i
      class="fa-solid mt-0.5"
      :class="tipo === 'aviso' ? 'fa-triangle-exclamation' : 'fa-circle-info text-slate-500 dark:text-slate-400'"
      aria-hidden="true"
    ></i>
    <div class="min-w-0"><slot /></div>
  </div>
</template>
