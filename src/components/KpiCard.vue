<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import {
  ArrowUpRight,
  ArrowDownRight,
  Wallet,
  Sprout,
  ShoppingBag,
  ShoppingCart,
} from "lucide-vue-next";
import { fmt } from "../utils";
import { useUiStore } from "../ui";
const ui = useUiStore();
const props = defineProps<{
  label: string;
  value: number;
  growth: number | null;
  series: number[];
  index: number;
  start: number;
}>();
const displayed = ref(0);
let frame = 0;
watch(
  () => [props.value, ui.motionEnabled] as const,
  ([value]) => {
    cancelAnimationFrame(frame);
    const from = displayed.value,
      begin = performance.now();
    if (!ui.motionEnabled) {
      displayed.value = value;
      return;
    }
    function tick(now: number) {
      const t = Math.min((now - begin) / 700, 1);
      displayed.value = from + (value - from) * (1 - (1 - t) ** 3);
      if (t < 1) frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
  },
  { immediate: true },
);
onBeforeUnmount(() => cancelAnimationFrame(frame));
const icons = [Wallet, Sprout, ShoppingBag, ShoppingCart];
const points = computed(() => {
  const ys = props.series,
    lo = Math.min(...ys) * 0.96,
    hi = Math.max(...ys) * 1.02;
  return ys
    .map(
      (y, i) =>
        `${(i / (ys.length - 1 || 1)) * 280},${48 - ((y - lo) / (hi - lo || 1)) * 40}`,
    )
    .join(" ");
});
</script>
<template>
  <article
    class="glass kpi"
    :class="`tone-${index}`"
    :style="{ '--order': index }"
  >
    <div class="kpi-top">
      <span>{{ label }}</span>
      <div class="kpi-icon">
        <component :is="icons[index]" :size="20" :stroke-width="1.6" />
      </div>
    </div>
    <div class="kpi-value">{{ fmt(displayed) }}<span>元 / 人</span></div>
    <div class="kpi-growth">
      <span
        v-if="growth !== null"
        :class="growth >= 0 ? 'positive' : 'negative'"
        ><component
          :is="growth >= 0 ? ArrowUpRight : ArrowDownRight"
          :size="13"
        />{{ Math.abs(growth).toFixed(1) }}%</span
      ><span>{{
        growth === null ? "单年观察" : `较 ${start} 年累计变化`
      }}</span>
    </div>
    <svg
      class="sparkline"
      viewBox="0 0 280 56"
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      <defs>
        <linearGradient :id="`spark-${index}`" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="currentColor" stop-opacity=".16" />
          <stop offset="100%" stop-color="currentColor" stop-opacity="0" />
        </linearGradient>
      </defs>
      <polygon
        :points="`0,56 ${points} 280,56`"
        :fill="`url(#spark-${index})`"
      />
      <polyline
        :points="points"
        fill="none"
        stroke="currentColor"
        stroke-width="1.8"
        stroke-linejoin="round"
      />
      <circle
        v-for="(point, i) in points.split(' ')"
        :key="i"
        :cx="point.split(',')[0]"
        :cy="point.split(',')[1]"
        r="2"
        fill="currentColor"
      />
    </svg>
  </article>
</template>
