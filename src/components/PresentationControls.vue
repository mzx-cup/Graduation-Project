<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import { Presentation, ChevronLeft, ChevronRight, X } from "lucide-vue-next";
import { useUiStore } from "../ui";
import { useDataStore } from "../store";

const ui = useUiStore(), store = useDataStore(), route = useRoute(), router = useRouter();
const steps = ["/methods","/pipeline","/overview","/dashboard","/gap","/data","/mining","/evaluation","/brief"];
const index = computed(() => steps.indexOf(route.path));
let restore: (() => void) | undefined;

function start() {
  const previous = route.fullPath;
  const filters = { start: store.start, end: store.end, selected: [...store.selected],
    sampleMode: store.sampleMode, benchmark: store.benchmark, pointFocus: store.pointFocus };
  restore = () => {
    Object.assign(store, filters);
    void router.replace(previous);
  };
  store.reset();
  ui.presenting = true;
  void router.replace(steps[0]);
}
function exit() {
  ui.presenting = false;
  restore?.();
  restore = undefined;
}
function move(delta: number) {
  const path = steps[index.value + delta];
  if (path) void router.replace(path);
}
function keydown(event: KeyboardEvent) {
  if (!ui.presenting || event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey ||
    document.querySelector('dialog[open], [aria-modal="true"], .local-chat, .chart-focus-panel') ||
    (event.target instanceof HTMLElement && event.target.closest('input,select,textarea,[contenteditable=true],[role=slider]'))) return;
  if (event.key === "Escape") exit();
  else if (event.key === "ArrowLeft" || event.key === "ArrowRight") {
    event.preventDefault();
    move(event.key === "ArrowLeft" ? -1 : 1);
  }
}
onMounted(() => window.addEventListener("keydown", keydown));
onBeforeUnmount(() => window.removeEventListener("keydown", keydown));
</script>
<template>
  <button v-if="!ui.presenting" class="present-button" aria-label="进入答辩模式"
    title="答辩模式 · 从研究方法开始，左右键翻页，Esc 退出" :disabled="!store.dataset" @click="start">
    <Presentation :size="17" /><span>答辩模式</span>
  </button>
  <div v-else class="present-steps">
    <button class="icon-button" aria-label="上一节" :disabled="index <= 0" @click="move(-1)"><ChevronLeft :size="18" /></button>
    <span>{{ index < 0 ? "探索" : (index+1) + " / " + steps.length }}</span>
    <button class="icon-button" aria-label="下一节" :disabled="index === steps.length - 1" @click="move(1)"><ChevronRight :size="18" /></button>
    <button class="present-button" aria-label="退出答辩模式" title="退出并恢复原筛选 (Esc)" @click="exit"><X :size="16" />退出</button>
  </div>
</template>
