<script setup>
const src = `${import.meta.env.BASE_URL}icons/icon.svg`
</script>

<template>
  <img
    :src="src"
    alt=""
    aria-hidden="true"
    draggable="false"
    class="block shrink-0 select-none"
  />
</template>
