<script setup lang="ts">
import { computed, ref, onMounted, onBeforeUnmount, watch, inject } from "vue";
import { ChartNoAxesColumnIncreasing, Flag, LoaderCircle, Sparkles } from "lucide-vue-next";
import ChartAnnotations from "./ChartAnnotations.vue";
import { annotationsChanged, readAnnotations, type ChartAnnotation } from "../chartAnnotations";
import { chartActionsKey } from "./chartActions";
import { exportChartPng } from "../chartExport";
import { useDataStore } from "../store";
import { chartPreview, sourceCatalogUrl, type ChartOrigin, type ChartPoint, type PointTrace } from "../pointDetails";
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
const emit = defineEmits<{hoverYear:[year:number|undefined]; select: [name: string]; coordinate: [series: number, index: number] }>();
const props = withDefaults(defineProps<{syncYears?:number[];hoverYear?:number; option: EChartsOption; label: string; context?: string; unit?: string; trace?: PointTrace; origin?: ChartOrigin; drill?: boolean }>(), { drill: true });
const store = useDataStore(),
  ui = useUiStore(),
  actions = inject(chartActionsKey, null);
const el = ref<HTMLElement>();
const preparing = ref(false);
const analyzing = computed(() => preparing.value || ui.chartAnalysisTitle === props.label);
const annotationDialog = ref<InstanceType<typeof ChartAnnotations>>();
const annotations = ref<ChartAnnotation[]>([]);
const annotationYears = computed(() => {
  const axis = Array.isArray(props.option.xAxis) ? props.option.xAxis[0] : props.option.xAxis;
  const categories = (axis as {data?: (string | number)[]} | undefined)?.data ?? [];
  return props.trace ? categories.map(Number).filter(year => Number.isInteger(year) && year >= 1900 && year <= 2100) : [];
});
const shownAnnotations = computed(() => annotations.value.filter(item => item.metric === props.trace?.metric &&
  annotationYears.value.includes(item.year) && (!item.city || store.selected.includes(item.city)))
  .sort((a,b) => a.year - b.year || a.title.localeCompare(b.title, "zh-CN")));
function loadAnnotations() { annotations.value = readAnnotations(); }
let instance: echarts.ECharts | undefined;
let observer: ResizeObserver | undefined;
let compact = false;
let visibility: IntersectionObserver | undefined;
let frame = 0;
let lastShape="";
let resizeFrame=0;

let lastWidth = 0, lastHeight = 0;
function scheduleRender() {
  if (frame) return;
  frame = requestAnimationFrame(() => { frame = 0; render(); });
}
function render(reset=false) {
  if (!instance) return;
  compact = (el.value?.clientWidth ?? 0) < 460;
  const option = { ...props.option, animation: ui.motionEnabled, animationDuration: ui.quick?190:350, animationDurationUpdate: ui.quick?155:255 };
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
  const previous = instance.getOption() as {series?: {type?: string; map?: string; center?: unknown; zoom?: number}[]};
  if (ui.presenting) {
    option.textStyle = { ...option.textStyle, fontSize: 15 };
    if (option.legend && !Array.isArray(option.legend)) {
      option.legend = { ...option.legend, type: "scroll",
        textStyle: { ...option.legend.textStyle, fontSize: 14 } };
    }
  }
  if (Array.isArray(option.series)) {
    option.series = option.series.map((item, index) => {
      const old = previous?.series?.[index];
      return item.type === "map" && old?.type === "map" && old.map === item.map
        ? { ...item, center: old.center as typeof item.center, zoom: old.zoom } : item;
    });
  }
  if (shownAnnotations.value.length && Array.isArray(option.series)) {
    const years = new Set(shownAnnotations.value.map(item => item.year));
    option.series.push({
      type: "line", data: [], silent: false, tooltip: {show: false},
      markLine: {symbol: ["none", "diamond"], symbolSize: 8, silent: false,
        lineStyle: {color: store.dark ? "#f3b779" : "#a45823", width: 1.8, type: "dashed", opacity: .9},
        label: {show: false}, emphasis: {lineStyle: {width: 3}},
        data: [...years].map(year => ({xAxis: String(year), name: "标注 " + year})),
      },
    });
  }
  // Only interpolate stable Cartesian series. Other charts must clear obsolete options.
  const lines=Array.isArray(option.series)?option.series:[];
  const shape=lines.length && lines.every(s=>s.type==="line"||s.type==="bar") && !option.dataZoom
    ? JSON.stringify([props.label,compact,ui.presenting,store.dark,ui.motionEnabled,lines.map(s=>[s.type,s.name]),shownAnnotations.value])
    : "";
  const update=!reset && !!shape && shape===lastShape;
  instance.setOption(option,{notMerge:!update});
  lastShape=shape;

}
// Map by calendar year, never by array position (slope cards only have endpoints).
let localHover=false;
function leavePlot(){
 if(localHover)emit("hoverYear",undefined);
 localHover=false;
}
function followYear(){
 if(!instance||localHover)return;
 const index=props.syncYears?.indexOf(props.hoverYear??NaN)??-1;
 if(index<0){
  instance.dispatchAction({type:"hideTip"});
  instance.dispatchAction({type:"updateAxisPointer",currTrigger:"leave"});
  return;
 }
 const x=instance.convertToPixel({xAxisIndex:0},index);
 if(typeof x==="number" && Number.isFinite(x))instance.dispatchAction({type:"showTip",x,y:instance.getHeight()/2});
}
watch(()=>[props.hoverYear,!!props.syncYears],followYear);
onMounted(() => {
  if (props.trace) {
    loadAnnotations();
    window.addEventListener(annotationsChanged, loadAnnotations);
    window.addEventListener("storage", loadAnnotations);
  }
  function initialize() {
    if (instance || !el.value) return;
    instance = echarts.init(el.value, undefined, { devicePixelRatio: Math.min(window.devicePixelRatio || 1, 2) });
    instance.getZr().on("mousemove",e=>{
      if(!instance||!props.syncYears)return;
      const pos=[e.offsetX,e.offsetY];
      if(!instance.containPixel({gridIndex:0},pos)){leavePlot();return}
      const index=Number(instance.convertFromPixel({xAxisIndex:0},e.offsetX));
      localHover=true;
      emit("hoverYear",props.syncYears[index]);
    });
    instance.getZr().on("globalout",leavePlot);
    instance.on("click", (item) => {
      if (item.componentType === "markLine" && item.name?.startsWith("标注 ")) {
        annotationDialog.value?.open(Number(item.name.slice(3)));
        return;
      }
      if (item.name) emit("select", item.name);
      if (item.componentType === "series" && typeof item.seriesIndex === "number") {
        emit("coordinate", item.seriesIndex, item.dataIndex);
      }
      if (props.drill !== false && item.componentType === "series" && typeof item.seriesIndex === "number") {
        const options = points();
        const selected = options.find(point => point.key === item.seriesIndex + ":" + item.dataIndex);
        if (selected) showPoint(selected, options);
      }
    });
    render();
  }
  // Offscreen charts do no canvas work until needed (including expanded charts).
  visibility = new IntersectionObserver(entries => {
    if (entries.some(entry => entry.isIntersecting)) { initialize(); visibility?.disconnect(); }
  }, { rootMargin: "180px" });
  visibility.observe(el.value!);
  if (actions)
    actions.value = {
      reset: () => render(true),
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
    if (!width || !height || !instance || (width === lastWidth && height === lastHeight)) return;
    lastWidth = width; lastHeight = height;
    if(resizeFrame)return;
    resizeFrame=requestAnimationFrame(()=>{
      resizeFrame=0;
      instance?.resize({width:lastWidth,height:lastHeight,silent:true});
      if((lastWidth<460)!==compact)scheduleRender();
    });
  });
  observer.observe(el.value!);
});
watch(
  () => [props.option, ui.motionEnabled, ui.quick, ui.presenting, shownAnnotations.value],
  scheduleRender,
  { flush: "post" },
);
onBeforeUnmount(() => {
  window.removeEventListener(annotationsChanged, loadAnnotations);
  window.removeEventListener("storage", loadAnnotations);
  if (actions) actions.value = null;
  cancelAnimationFrame(frame);
  cancelAnimationFrame(resizeFrame);
  visibility?.disconnect();
  observer?.disconnect();
  instance?.dispose();
});
function points(): ChartPoint[] {
  const configs = props.option.series;
  const series = Array.isArray(configs) ? configs : configs ? [configs] : [];
  const category = Array.isArray(props.option.xAxis) ? props.option.xAxis[0] : props.option.xAxis;
  const labels = (category as { data?: (string | number)[] } | undefined)?.data;
  const legend = (instance?.getOption() as {legend?: {selected?: Record<string,boolean>}[]} | undefined)?.legend ?? [];
  const cities = store.dataset?.meta.cities ?? store.selected;
  return series.flatMap((entry, si) => {
    if (entry.name && legend.some(item => item.selected?.[entry.name!] === false)) return [];
    const source = (entry as {data?: unknown[]}).data ?? [];
    return source.slice(0, 100).flatMap((raw, di) => {
      const datum = raw && typeof raw === "object" && !Array.isArray(raw) ? raw as {name?: string; value?: unknown} : undefined;
      const value = datum ? datum.value : raw;
      if (value == null || value === "-" || (Array.isArray(value) && value.every(x=>x==null))) return [];
      const parts = [datum?.name, labels?.[di], entry.name].filter(x=>x != null && String(x).length);
      const descriptor = parts.join(" · ");
      const cityMatches = cities.filter(city => descriptor.includes(city));
      const yearMatches = [...new Set([...descriptor.matchAll(/20(?:1[3-9]|2[0-6])/g)].map(x=>Number(x[0])))];
      const population = /城镇/.test(descriptor) && !/农村/.test(descriptor) ? "城镇" :
        /农村/.test(descriptor) && !/城镇/.test(descriptor) ? "农村" : props.trace?.population;
      const city = props.trace?.city ?? (cityMatches.length===1 ? cityMatches[0] : undefined);
      const year = yearMatches.length===1 ? yearMatches[0] : props.trace?.year;
      const values = (Array.isArray(value) ? value : [value]).filter((item):item is string|number =>
        typeof item==="string" || typeof item==="number" && Number.isFinite(item));
      if (!values.length) return [];
      return [{
        key: si+":"+di, title:props.label, context:props.context ?? store.selected.join("、")+" · "+store.start+"—"+store.end,
        label:descriptor || "数据点 "+(di+1), values, unit:props.unit ?? props.trace?.unit,
        city, year, population, region:props.trace?.region, metric:props.trace?.metric,
        cities:[...store.selected], start:store.start, end:store.end,
        version:props.trace || !props.context || props.context.startsWith("正式研究数据") ? store.dataset?.meta.datasetVersion : undefined,
      }];
    });
  });
}
async function snapshotPreview() {
  const chart = instance;
  if (!chart) return;
  if (!chart.getZr().animation.isFinished()) {
    await new Promise<void>((resolve) => {
      const finish = () => {
        window.clearTimeout(timeout);
        chart.off("finished", finish);
        resolve();
      };
      const timeout = window.setTimeout(finish, 650);
      chart.on("finished", finish);
    });
  }
  if (chart.isDisposed()) return;
  for (const pixelRatio of [1.5, 1, 0.75, 0.5]) {
    const preview = chartPreview(chart.getDataURL({
      type: "jpeg", pixelRatio, backgroundColor: store.dark ? "#16233b" : "#f5f8ff",
    }));
    if (preview) return preview;
  }
}
async function showPoint(point: ChartPoint, options: ChartPoint[]) {
  let preview: string | undefined;
  try { preview = await snapshotPreview(); } catch { /* Point details also work without an image. */ }
  if (instance && !instance.isDisposed()) ui.pointSelection = {point, options, preview, annotations:shownAnnotations.value};
}
function openPoints() {
  const options = points();
  if (options[0]) showPoint(options[0],options);
  else ui.notify("当前图表没有可展开的数据点","info");
}
async function analyze() {
  if (analyzing.value) return;
  preparing.value = true;
  try { await prepareAnalysis(); }
  finally { preparing.value = false; }
}
async function prepareAnalysis() {
  let preview: string | undefined;
  try { preview = await snapshotPreview(); } catch { /* Report the unavailable snapshot below. */ }
  if (!preview) { ui.notify("暂时无法截取图表，请等图表加载后重试", "info"); return; }
  const list = <T,>(value: T | T[] | undefined) => value === undefined ? [] : Array.isArray(value) ? value : [value];
  const option = props.option;
  const axis = (items: unknown) => list(items).map((item) => {
    const a = item as { name?: string; data?: unknown[] };
    return { name: a.name, categories: a.data?.slice(0, 80) };
  });
  const current = instance?.getOption() as { legend?: { selected?: Record<string, boolean> }[]; dataZoom?: {start?: number; end?: number}[] } | undefined;
  const series = list(option.series).filter((item) => {
    const name = item.name;
    return !name || !current?.legend?.some(legend => legend.selected?.[name] === false);
  }).slice(0, 14).map((item) => {
    const s = item as { name?: string; type?: string; data?: unknown[] };
    return { name: s.name, type: s.type, count: s.data?.length, data: s.data?.slice(0, 80).map((point) =>
      point && typeof point === "object" && !Array.isArray(point) && "value" in point
        ? {name: "name" in point ? point.name : undefined, value: point.value} : point) };
  });
  const context = props.context ?? [store.selected.join("、"), store.start + "—" + store.end].join(" · ");
  const snapshot = { title: props.label, context, unit: props.unit, x: axis(option.xAxis), y: axis(option.yAxis),
    radar: option.radar, zoom: current?.dataZoom?.map(z => ({startPercent:z.start,endPercent:z.end})), series };
  for (let length = 70; JSON.stringify(snapshot).length > 6800 && length >= 0; length -= 10) {
    for (const item of series) if (item.data) item.data = item.data.slice(0, length);
  }
  const evidence = JSON.stringify(snapshot);
  if (evidence.length > 8000 || !series.some(item => item.data?.length)) {
    ui.notify("当前图表缺少可解读的数据，请调整筛选后重试", "info");
    return;
  }
  ui.chartQuestion = {
    title: props.label, evidence, preview, annotations:shownAnnotations.value,
    context: [context, props.unit ?? props.trace?.unit].filter(Boolean).join(" · "),
    origin: props.origin ?? {label: "正式研究数据 · 数据与来源目录",
      url: sourceCatalogUrl(), version: store.dataset?.meta.datasetVersion},
  };
}
</script>
<template>
  <div class="chart chart-with-ai">
    <div ref="el" class="chart-canvas" role="img" :aria-label="label"></div>
    <div class="chart-analysis-tools">
      <button v-if="trace && annotationYears.length" class="chart-annotation-button" type="button" @click="annotationDialog?.open()">
        <Flag :size="14" /> 事件标注 <span v-if="shownAnnotations.length">{{shownAnnotations.length}}</span>
      </button>
      <button v-if="drill !== false" type="button" class="point-open" @click="openPoints"><ChartNoAxesColumnIncreasing :size="14" /> 查看数据点</button>
      <button type="button" class="chart-ai-button" :class="{'is-analyzing':analyzing}" :disabled="analyzing" :aria-busy="analyzing" :aria-label="'AI 分析：' + label" @click="analyze">
        <LoaderCircle v-if="analyzing" :size="14" class="busy-spin" /><Sparkles v-else :size="14" class="chart-spark" />{{analyzing ? '分析中' : 'AI 分析'}}
      </button>
    </div>
    <ChartAnnotations v-if="trace && annotationYears.length" ref="annotationDialog" :metric="trace.metric" :years="annotationYears" :cities="store.selected" :items="shownAnnotations" />
  </div>
</template>
