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
  series: (number | null)[];
  index: number;
  start: number;
  note: string;
}>();
const inspected = ref<number>();
const selectedIndex = computed(() =>
  inspected.value === undefined
    ? undefined
    : Math.min(inspected.value, props.series.length - 1),
);
const pointX = (index: number) =>
  props.series.length === 1 ? 140 : (index * 280) / (props.series.length - 1);
function inspect(event: PointerEvent) {
  const rect = (event.currentTarget as SVGElement).getBoundingClientRect();
  inspected.value = Math.max(
    0,
    Math.round(
      ((event.clientX - rect.left) / rect.width) * (props.series.length - 1),
    ),
  );
}
function step(delta: number) {
  inspected.value = Math.max(
    0,
    Math.min(
      props.series.length - 1,
      (selectedIndex.value ?? props.series.length - 1) + delta,
    ),
  );
}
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
const growthNote = computed(() =>
  props.growth === null ? props.note : `较 ${props.start} 年累计变化`,
);
const segments = computed(() => {
  const values = props.series.filter((v): v is number => v !== null);
  if (!values.length) return [];
  const lo = Math.min(...values) * 0.96,
    hi = Math.max(...values) * 1.02;
  const lines: { x: number; y: number }[][] = [];
  props.series.forEach((v, i) => {
    if (v === null) return;
    if (i === 0 || props.series[i - 1] === null) lines.push([]);
    lines.at(-1)!.push({
      x:
        props.series.length === 1 ? 140 : (i * 280) / (props.series.length - 1),
      y: 48 - ((v - lo) / (hi - lo || 1)) * 40,
    });
  });
  return lines.map((points) => ({
    points,
    path: points.map((p) => `${p.x},${p.y}`).join(" "),
  }));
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
    <div
      v-if="selectedIndex !== undefined && selectedIndex >= 0"
      class="kpi-growth inspect-readout"
    >
      {{ start + selectedIndex }} 年 ·
      {{
        series[selectedIndex] === null
          ? "暂无记录"
          : fmt(series[selectedIndex]!, 2) + " 元 / 人"
      }}
    </div>
    <div v-else class="kpi-growth">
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
      tabindex="0"
      role="slider"
      :aria-label="label + '逐年查看'"
      :aria-valuemin="start"
      :aria-valuemax="start + series.length - 1"
      :aria-valuenow="start + (selectedIndex ?? series.length - 1)"
      :aria-valuetext="
        start +
        (selectedIndex ?? series.length - 1) +
        '年 ' +
        (series[selectedIndex ?? series.length - 1] ?? '无记录')
      "
      @pointermove="inspect"
      @pointerdown="inspect"
      @pointerleave="inspected = undefined"
      @blur="inspected = undefined"
      @keydown.left.prevent="step(-1)"
      @keydown.right.prevent="step(1)"
      @keydown.home.prevent="inspected = 0"
      @keydown.end.prevent="inspected = series.length - 1"
    >
      <defs>
        <linearGradient :id="`spark-${index}`" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="currentColor" stop-opacity=".16" />
          <stop offset="100%" stop-color="currentColor" stop-opacity="0" />
        </linearGradient>
      </defs>
      <g v-for="line in segments" :key="line.points[0].x">
        <polygon
          :points="`${line.points[0].x},56 ${line.path} ${line.points.at(-1)!.x},56`"
          :fill="`url(#spark-${index})`"
        />
        <polyline
          :points="line.path"
          fill="none"
          stroke="currentColor"
          stroke-width="1.8"
          stroke-linejoin="round"
        />
        <circle
          v-for="point in line.points"
          :key="point.x"
          :cx="point.x"
          :cy="point.y"
          r="2"
          fill="currentColor"
        />
      </g>
      <line
        v-if="selectedIndex !== undefined"
        :x1="pointX(selectedIndex)"
        :x2="pointX(selectedIndex)"
        y1="0"
        y2="56"
        stroke="currentColor"
        stroke-dasharray="4 3"
      />
    </svg>
  </article>
</template>
