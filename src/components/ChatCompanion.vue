<script setup lang="ts">
defineProps<{ appearance: "robot" | "cat" | "sprout"; active?: boolean }>();
</script>

<template>
  <span class="companion" :class="['companion--' + appearance, { 'companion--active': active }]" aria-hidden="true">
    <span class="companion-shadow"></span>
    <span class="companion-body">
      <i class="companion-foot companion-foot-left"></i><i class="companion-foot companion-foot-right"></i>
      <i class="companion-belly"></i>
    </span>
    <span class="companion-head">
      <i class="companion-ear companion-ear-left"></i><i class="companion-ear companion-ear-right"></i>
      <i class="companion-top"></i>
      <span class="companion-face">
        <i class="companion-eye"></i><i class="companion-eye"></i>
        <i class="companion-smile"></i>
      </span>
    </span>
  </span>
</template>

