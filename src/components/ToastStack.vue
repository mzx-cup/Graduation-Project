<script setup lang="ts">
import { CheckCheck, Info, CircleAlert, X } from "lucide-vue-next";
import { useUiStore } from "../ui";
const ui = useUiStore();
</script>
<template>
  <Teleport to="body"
    ><div class="toast-stack" aria-live="polite" aria-atomic="false">
      <TransitionGroup name="toast"
        ><div
          v-for="t in ui.toasts"
          :key="t.id"
          class="toast glass"
          :class="`toast-${t.kind}`"
          role="status"
        >
          <CheckCheck v-if="t.kind === 'success'" :size="18" /><CircleAlert
            v-else-if="t.kind === 'error'"
            :size="18"
          /><Info v-else :size="18" /><span>{{ t.message }}</span
          ><button
            class="icon-button"
            aria-label="关闭提示"
            @click="ui.dismiss(t.id)"
          >
            <X :size="14" />
          </button></div
      ></TransitionGroup></div
  ></Teleport>
</template>
