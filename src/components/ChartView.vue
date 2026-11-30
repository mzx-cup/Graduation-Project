<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, watch, inject } from "vue";
import { chartActionsKey } from "./chartActions";
import { exportChartPng } from "../chartExport";
import { useDataStore } from "../store";
import { useUiStore } from "../ui";
import * as echarts from "echarts/core";
import {
  LineChart,
  BarChart,
  ScatterChart,
  HeatmapChart,
  PieChart,
  RadarChart,
} from "echarts/charts";
import {
  GridComponent,
  TooltipComponent,
  LegendComponent,
  VisualMapComponent,
  RadarComponent,
  DataZoomComponent,
  MarkLineComponent,
  TitleComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { EChartsOption } from "echarts";
echarts.use([
  LineChart,
  BarChart,
  ScatterChart,
  HeatmapChart,
  PieChart,
  RadarChart,
  GridComponent,
  TooltipComponent,
  LegendComponent,
  VisualMapComponent,
  RadarComponent,
  DataZoomComponent,
  MarkLineComponent,
  TitleComponent,
  CanvasRenderer,
]);
const props = defineProps<{ option: EChartsOption; label: string; context?: string; unit?: string }>();
const store = useDataStore(),
  ui = useUiStore(),
  actions = inject(chartActionsKey, null);
const el = ref<HTMLElement>();
let instance: echarts.ECharts | undefined;
let observer: ResizeObserver | undefined;
let compact = false;
let visibility: IntersectionObserver | undefined;
let frame = 0;
let lastWidth = 0, lastHeight = 0;
function scheduleRender() {
  if (frame) return;
  frame = requestAnimationFrame(() => { frame = 0; render(); });
}
function render() {
  if (!instance) return;
  compact = (el.value?.clientWidth ?? 0) < 460;
  const option = { ...props.option, animation: ui.motionEnabled, animationDuration: 350, animationDurationUpdate: 220 };
  if (
    compact &&
    option.legend &&
    !Array.isArray(option.legend) &&
    option.legend.show !== false
  ) {
    option.legend = {
      ...option.legend,
      type: "scroll",
      pageIconSize: 9,
      pageTextStyle: { color: "#9aa8be", fontSize: 9 },
      width: "92%",
    };
  }
  instance.setOption(option, { notMerge: true });
}
onMounted(() => {
  function initialize() {
    if (instance || !el.value) return;
    instance = echarts.init(el.value, undefined, { devicePixelRatio: Math.min(window.devicePixelRatio || 1, 2) });
    render();
  }
  // Offscreen charts do no canvas work until needed (including expanded charts).
  visibility = new IntersectionObserver(entries => {
    if (entries.some(entry => entry.isIntersecting)) { initialize(); visibility?.disconnect(); }
  }, { rootMargin: "180px" });
  visibility.observe(el.value!);
  if (actions)
    actions.value = {
      reset: render,
      exportPng: async (title) => {
        if (!instance) throw new Error("Chart is unavailable");
        const fixed = props.context ?? (props.label.includes("2024")
          ? "2024 年结构截面"
          : `${store.start}—${store.end}`);
        const unit = props.unit ?? (/消费率|增长率|恩格尔|占比/.test(props.label)
          ? "%"
          : /收支比|收入比|消费比|收支差距热力/.test(props.label)
            ? "倍"
            : /雷达|综合得分/.test(props.label)
              ? "标准化或模型分值"
              : "元 / 人（名义）");
        await exportChartPng(
          instance,
          title,
          `${fixed}${props.context ? '' : ` · ${store.selected.join("、")}`} · ${unit}`,
          store.dark,
        );
      },
    };
  observer = new ResizeObserver(() => {
    const width = el.value?.clientWidth ?? 0, height = el.value?.clientHeight ?? 0;
    if (width === lastWidth && height === lastHeight) return;
    lastWidth = width; lastHeight = height;
    if (!instance) return;
    instance.resize({ width, height });
    if ((width < 460) !== compact) scheduleRender();
  });
  observer.observe(el.value!);
});
watch(
  () => [props.option, ui.motionEnabled],
  scheduleRender,
  { flush: "post" },
);
onBeforeUnmount(() => {
  if (actions) actions.value = null;
  cancelAnimationFrame(frame);
  visibility?.disconnect();
  observer?.disconnect();
  instance?.dispose();
});
</script>
<template>
  <div ref="el" class="chart" role="img" :aria-label="label"></div>
</template>
