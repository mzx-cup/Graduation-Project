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
  value: number | null;
  growth: number | null;
  series: number[];
  index: number;
  start: number;
  /** 实际参与计算的基期年份（窗口内第一个有观测的年份），缺测时可能晚于 start。 */
  growthBase?: number | null;
  /** 窗口内存在缺测年份时为 true，用于提示读数并非全期覆盖。 */
  partial?: boolean;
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
      displayed.value = value ?? 0;
      return;
    }
    const target = value ?? 0;
    function tick(now: number) {
      const t = Math.min((now - begin) / 700, 1);
      displayed.value = from + (target - from) * (1 - (1 - t) ** 3);
      if (t < 1) frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
  },
  { immediate: true },
);
onBeforeUnmount(() => cancelAnimationFrame(frame));
const icons = [Wallet, Sprout, ShoppingBag, ShoppingCart];
/** 增长率不可计算时的说明：区分“整期无数据”与“窗口内只有一年有观测”。 */
const growthNote = computed(() => {
  if (props.growth !== null) {
    const base = props.growthBase ?? props.start;
    return `较 ${base} 年累计变化`;
  }
  return props.value === null ? "本期无观测" : "窗口内仅一年有观测";
});
const points = computed(() => {
  const ys = props.series;
  if (ys.length < 2) return "";
  const lo = Math.min(...ys) * 0.96,
    hi = Math.max(...ys) * 1.02;
  return ys
    .map(
      (y, i) =>
        `${(i / (ys.length - 1)) * 280},${48 - ((y - lo) / (hi - lo || 1)) * 40}`,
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
    <div class="kpi-value">
      <template v-if="value !== null">{{ fmt(displayed) }}</template>
      <template v-else>—</template><span>元 / 人</span>
    </div>
    <div class="kpi-growth">
      <span
        v-if="growth !== null"
        :class="growth >= 0 ? 'positive' : 'negative'"
        ><component
          :is="growth >= 0 ? ArrowUpRight : ArrowDownRight"
          :size="13"
        />{{ Math.abs(growth).toFixed(1) }}%</span
      ><span>{{ growthNote }}</span>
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
