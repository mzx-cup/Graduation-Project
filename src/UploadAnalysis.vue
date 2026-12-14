<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { ArrowRight, Check, Cpu, FileUp, LoaderCircle } from "lucide-vue-next";
import type { EChartsOption } from "echarts";
import ChartView from "./components/ChartView.vue";
import { useDataStore } from "./store";

const props = defineProps<{ mode: "upload" | "forecast" }>();

type Point = { year: number; value: number };
type Errors = {mae:number;rmse:number};
type Series = {
  backtest?: { folds: {year:number;actual:number;baseline:number;linear:number}[]; baseline:Errors;linear:Errors } | null;
  dimensions: Record<string, string>;
  points: Point[];
  forecast: (Point & { lastYear: number; change: number; trainingCount: number }) | null;
};
type Upload = { id: string; filename: string; rowCount: number };
type Report = { inputRows: number; removedRows: number; mapping: Record<string, string>; issues: { line: number; reason: string }[] };
type Analysis = { series: Series[]; interpretation?: string | null; report?: Report | null; model?: string | null };
type Stage = "reading" | "mapping" | "cleaning" | "saving" | "done" | "failed";
type Job = { id: string; stage: Stage; model: string; error?: string; report?: Report };
const phases = [
  { key: "reading", label: "读取表格" },
  { key: "mapping", label: "AI 识别字段" },
  { key: "cleaning", label: "清洗与核验" },
  { key: "saving", label: "入库并更新" },
] as const;
const fieldNames: Record<string, string> = {
  year: "年份", value: "数值", city: "城市", region: "区县", population: "人群", indicator: "指标", unit: "单位",
};
const base = "/api/uploads";
const store = useDataStore();
const uploads = ref<Upload[]>([]);
const current = ref("");
const analysis = ref<Analysis | null>(null);
const group = ref(0);
const saving = ref(false);
const loading = ref(false);
const interpreting = ref(false);
const hint = ref("");
const job = ref<Job | null>(null);
const stageIndex = computed(() => job.value?.stage === "done" ? phases.length : phases.findIndex((item) => item.key === job.value?.stage));
const taskKey = "urban-rural:active-cleaning";
let poll: ReturnType<typeof setTimeout> | undefined;
let disposed = false;
const error = ref("");
const aiError = ref("");
const interpretation = ref("");
let revision = 0;
let interpretationRequest: AbortController | undefined;

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : `请求失败（${response.status}）`);
  }
  return response.json();
}

function resetInterpretation() {
  interpretationRequest?.abort();
  interpreting.value = false;
  interpretation.value = "";
  aiError.value = "";
}

async function refreshUploads() {
  uploads.value = await request<Upload[]>(base);
}

async function selectDataset(id: string) {
  const load = ++revision;
  current.value = id;
  group.value = 0;
  resetInterpretation();
  analysis.value = null;
  loading.value = true;
  error.value = "";
  hint.value = "";
  try {
    const result = await request<Analysis>(`${base}/${id}`);
    if (load === revision) analysis.value = result;
  } catch (cause) {
    if (load === revision) error.value = (cause as Error).message;
  } finally {
    if (load === revision) loading.value = false;
  }
}

function trackCleaning(id: string) {
  if (disposed) return;
  poll = setTimeout(async () => {
    try {
      const update = await request<Job>(`${base}/jobs/${id}`);
      if (disposed) return;
      job.value = update;
      if (update.stage === "failed") {
        error.value = update.error || "清洗未完成";
      } else if (update.stage === "done") {
        await selectDataset(id);
        if (disposed) return;
        hint.value = "清洗结果已入库，数据表和图表已更新";
        await refreshUploads();
      } else {
        trackCleaning(id);
        return;
      }
      sessionStorage.removeItem(taskKey);
      saving.value = false;
    } catch (cause) {
      if (disposed) return;
      error.value = (cause as Error).message;
      saving.value = false;
    }
  }, 650);
}

async function upload(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  if (!file || saving.value) return;
  saving.value = true;
  resetInterpretation();
  hint.value = "";
  error.value = "";
  job.value = null;
  try {
    const result = await request<Job>(`${base}?filename=${encodeURIComponent(file.name)}`, {
      method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file,
    });
    sessionStorage.setItem(taskKey, result.id);
    if (disposed) return;
    job.value = result;
    trackCleaning(result.id);
  } catch (cause) {
    error.value = (cause as Error).message;
    saving.value = false;
  }
}

async function interpret() {
  resetInterpretation();
  const controller = new AbortController();
  interpretationRequest = controller;
  interpreting.value = true;
  try {
    const result = await request<{ text: string; model: string; groupCount: number }>(
      `${base}/${current.value}/interpret?group=${group.value}`, { method: "POST", signal: controller.signal },
    );
    if (!controller.signal.aborted) {
      interpretation.value = `${result.model} · ${result.text}`;
    }
  } catch (cause) {
    if (!controller.signal.aborted) aiError.value = (cause as Error).message;
  } finally {
    if (!controller.signal.aborted) interpreting.value = false;
  }
}

function label(series: Series) {
  return Object.values(series.dimensions).filter(Boolean).join(" · ") || "年度数值";
}

const selected = computed(() => analysis.value?.series[group.value]);
const chart = computed<EChartsOption>(() => {
  const series = selected.value;
  if (!series) return {};
  const forecast = series.forecast;
  const anchor = series.points.find((point) => point.year === forecast?.lastYear);
  const points = series.points.map((point) => [point.year, point.value]);
  const text = store.dark ? "#c5d5ed" : "#445774";
  const lines = store.dark ? "#41516a" : "#d7e0ed";
  return {
    tooltip: { trigger: "axis" },
    legend: { bottom: 0, textStyle: { color: text } },
    grid: { left: 24, right: 36, top: 28, bottom: 47, containLabel: true },
    xAxis: {
      type: "value", scale: true, minInterval: 1, splitNumber: 4,
      axisLabel: { formatter: (year: number) => String(year), color: text },
      splitLine: { lineStyle: { color: lines } },
    },
    yAxis: {
      type: "value", name: series.dimensions.unit, scale: true,
      nameTextStyle: { color: text }, axisLabel: { color: text },
      splitLine: { lineStyle: { color: lines } },
    },
    series: [
      { name: "实际数据", type: "line", data: points, symbolSize: 8, color: "#3184df" },
      ...(props.mode === "forecast" && forecast && anchor ? [{
        name: "2026 年预测", type: "line" as const, symbolSize: 9, color: "#ad59db",
        lineStyle: { type: "dashed" as const },
        data: [[anchor.year, anchor.value], [forecast.year, forecast.value]],
      }] : []),
    ],
  };
});
const chartSource = computed(() => current.value === "research" ? "正式研究数据 · 2020—2025"
  : (uploads.value.find(item => item.id === current.value)?.filename ?? "上传文件") + " · 已清洗数据");
const uploadOrigin = computed(() => current.value === "research" ? undefined : {label: chartSource.value});
const peers = computed(() => {
  const target = selected.value;
  if (!target?.forecast) return [];
  return (analysis.value?.series ?? []).filter(item => item.forecast &&
    ["indicator", "unit", "population"].every(key => item.dimensions[key] === target.dimensions[key]))
    .sort((a,b) => b.forecast!.value - a.forecast!.value);
});
const peerChart = computed<EChartsOption>(() => ({
  tooltip: {trigger:"axis"}, grid:{left:18,right:30,top:25,bottom:30,containLabel:true},
  xAxis:{type:"value", scale:true}, yAxis:{type:"category",inverse:true,data:peers.value.slice(0,12).map(label),axisLabel:{width:125,overflow:"truncate"}},
  series:[{type:"bar", name:"2026 预测", color:"#8179eb", data:peers.value.slice(0,12).map(item=>item.forecast!.value)}],
}));
const growthChart = computed<EChartsOption>(() => {
  const points = selected.value?.points.filter(point=>point.year<2026) ?? [];
  const changes = points.map(p => {
    const before = points.find(item=>item.year===p.year-1);
    return before && before.value>0 ? Number(((p.value/before.value-1)*100).toFixed(2)) : null;
  });
  const estimate=selected.value?.forecast;
  const last=points.at(-1);
  const forecastChange=estimate && last?.year===2025 && last.value>0 ? Number((estimate.change/last.value*100).toFixed(2)):null;
  return { tooltip:{trigger:"axis"},grid:{left:16,right:18,top:25,bottom:42,containLabel:true},
    legend:{bottom:0},xAxis:{type:"category",data:[...points.map(point=>point.year),"2026 预测"]},
    yAxis:{type:"value",name:"%"},series:[{type:"bar",name:"历史同比",data:changes},
      {type:"bar",name:"外推同比",data:[...points.map(()=>null),forecastChange],color:"#ad59db"}] };
});
const format = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 4 });
const formatChange = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 4, signDisplay: "exceptZero" });

onMounted(() => {
  if (props.mode === "forecast") void selectDataset("research");
  const active = props.mode === "upload" ? sessionStorage.getItem(taskKey) : null;
  if (active) {
    saving.value = true;
    trackCleaning(active);
  }
  void refreshUploads().catch((cause: Error) => { error.value = cause.message; });
});
onBeforeUnmount(() => {
  disposed = true;
  ++revision;
  clearTimeout(poll);
  interpretationRequest?.abort();
});
</script>

<template>
  <div class="upload-page">
    <header class="upload-heading">
      <h2>{{ mode === "forecast" ? "2026 年预测" : "上传与清洗记录" }}</h2>
      <p v-if="mode === 'upload'">上传年度表格，由本地 AI 识别字段。清洗结果入库后，数据表和图表会自动更新。</p><p v-else>选择正式研究数据或已清洗的数据集，查看 2026 年外推结果。</p>
    </header>
    <section class="glass upload-panel upload-intake">
      <div class="upload-form">
        <label v-if="mode === 'upload'" class="button primary upload-button">
          <FileUp :size="18" />
          {{ saving ? "正在处理文件…" : "上传表格" }}
          <input type="file" aria-label="上传表格" accept=".csv,.xlsx" :disabled="saving" @change="upload" />
        </label>
        <label class="upload-field">{{ mode === "forecast" ? "预测数据源" : "查看上传记录" }}
          <select :value="current" :disabled="saving" @change="selectDataset(($event.target as HTMLSelectElement).value)">
            <option value="" disabled>选择历史数据集</option>
            <option v-for="item in uploads" :key="item.id" :value="item.id">{{ item.filename }}（{{ item.rowCount }} 行）</option>
            <option v-if="mode === 'forecast'" value="research">正式研究数据（2020—2025）</option>
          </select>
        </label>
      </div>
      <div v-if="mode === 'upload'" class="upload-guidance">
        <p>支持 5 MB 以内的 CSV 或 XLSX 首张工作表。每行需有年度和数值，可带城市、区县、城乡、指标和单位。</p>
        <a download="annual-template.csv" href="data:text/csv;charset=utf-8,%EF%BB%BFyear%2Cvalue%0A2023%2C100%0A2024%2C110%0A2025%2C120">下载 CSV 模板 <ArrowRight :size="13" /></a>
      </div>
      <div v-if="job" class="cleaning-progress" :data-stage="job.stage" role="status">
        <span class="cleaning-model"><Cpu :size="15" /> Ollama · {{ job.model }}</span>
        <ol>
          <li v-for="(phase, index) in phases" :key="phase.key" :class="{ active: stageIndex === index, complete: index < stageIndex }" :aria-current="stageIndex === index ? 'step' : undefined">
            <Check v-if="index < stageIndex" :size="14" /><LoaderCircle v-else-if="stageIndex === index" class="cleaning-spinner" :size="14" />
            <span>{{ phase.label }}</span>
          </li>
        </ol>
      </div>
      <p v-if="hint" class="upload-success" role="status">{{ hint }}</p>
      <p v-if="error" class="upload-error" role="alert">{{ error }}</p>
      <details v-if="job?.stage === 'failed' && job.report?.issues.length" class="cleaning-report">
        <summary>查看清洗问题</summary>
        <ul><li v-for="item in job.report.issues" :key="item.line">第 {{ item.line }} 行 · {{ item.reason }}</li></ul>
      </details>
    </section>
    <Transition name="upload-result">
      <section v-if="selected" :key="current" class="glass upload-panel upload-results">
        <header class="upload-result-head">
          <div><h2>{{ current === "research" ? "正式研究走势" : "清洗结果" }}</h2>
            <p v-if="analysis?.report">读取 {{ analysis.report.inputRows }} 行 · 入库 {{ analysis.report.inputRows - analysis.report.removedRows }} 行 · 排除 {{ analysis.report.removedRows }} 行</p>
          </div>
          <span v-if="analysis?.model" class="cleaning-model"><Cpu :size="15" /> {{ analysis.model }}</span>
        </header>
        <div class="upload-form">
          <label class="upload-field">指标序列
            <select v-model.number="group" @change="resetInterpretation">
              <option v-for="(item, index) in analysis?.series" :key="index" :value="index">{{ label(item) }}</option>
            </select>
          </label>
          <button class="button subtle" :disabled="interpreting || saving" @click="interpret">{{ interpreting ? "本地 AI 正在解读…" : "解读当前序列" }}</button>
        </div>
        <p v-if="mode === 'forecast' && selected.forecast" class="upload-forecast">
          2026 年预测 <strong>{{ format.format(selected.forecast.value) }} {{ selected.dimensions.unit }}</strong>
          <span>较 {{ selected.forecast.lastYear }} 年 {{ formatChange.format(selected.forecast.change) }}</span>
        </p>
        <p v-else-if="mode === 'forecast'" class="upload-note">此序列在 2026 年前的有效观测不足 3 年。</p>
        <ChartView class="upload-chart" :option="chart" :label="label(selected)" :context="chartSource" :origin="uploadOrigin" :unit="selected.dimensions.unit" />
        <p v-if="mode === 'forecast'" class="upload-note">预测采用 2026 年前实际观测进行线性外推。文件中的 2026 年实测值会同时显示。</p>
        <section v-if="mode === 'forecast'" class="experiment">
          <h3>滚动回测 · 一年期预测</h3>
          <template v-if="selected.backtest">
            <p>每轮只用目标年以前至少 3 个观测训练，上一年缺测时跳过。共 {{selected.backtest.folds.length}} 轮，误差单位为{{selected.dimensions.unit || "原序列单位"}}，越低越好。小样本结果仅供探索。</p>
            <div class="table-scroll"><table class="data-table">
              <thead><tr><th>模型</th><th>平均绝对误差 MAE</th><th>均方根误差 RMSE</th></tr></thead>
              <tbody><tr v-for="key in (['baseline','linear'] as const)" :key="key">
                <td>{{key==='baseline'?'沿用上年值':'线性回归'}}</td>
                <td>{{format.format(selected.backtest[key].mae)}}</td><td>{{format.format(selected.backtest[key].rmse)}}</td>
              </tr></tbody>
            </table></div>
            <details><summary>逐年查看预测与实测值</summary>
              <div class="table-scroll"><table class="data-table"><thead><tr><th>年份</th><th>实测</th><th>上年值</th><th>线性预测</th></tr></thead>
              <tbody><tr v-for="f in selected.backtest.folds" :key="f.year"><td>{{ f.year }}</td>
                <td>{{format.format(f.actual)}}</td><td>{{format.format(f.baseline)}}</td><td>{{format.format(f.linear)}}</td>
              </tr></tbody></table></div>
            </details>
          </template>
          <p v-else>没有满足回测条件的年份。至少需要三个训练观测和紧接其后的一个实测年度。</p>
        </section>
        <div v-if="mode === 'forecast' && selected.forecast" class="forecast-charts">
          <section><h3>历史与外推同比</h3><ChartView :option="growthChart" :label="label(selected) + '历史与外推同比'" :context="chartSource" :origin="uploadOrigin" unit="%" /></section>
          <section><h3>同口径预测对比</h3><ChartView :option="peerChart" label="同指标同人群 2026 预测对比" :context="chartSource" :origin="uploadOrigin" :unit="selected.dimensions.unit" /></section>
        </div>
        <p v-if="interpretation || analysis?.interpretation" class="upload-insight" role="status">{{ interpretation || analysis?.interpretation }}</p>
        <p v-if="aiError" class="upload-error" role="alert">{{ aiError }}</p>
        <details v-if="analysis?.report" class="cleaning-report">
          <summary>字段映射与排除记录</summary>
          <dl><template v-for="(source, field) in analysis.report.mapping" :key="field"><dt>{{ fieldNames[field] }}</dt><dd>{{ source }}</dd></template></dl>
          <ul v-if="analysis.report.issues.length"><li v-for="item in analysis.report.issues" :key="item.line">第 {{ item.line }} 行 · {{ item.reason }}</li></ul>
        </details>
        <div v-if="current !== 'research'" class="upload-table table-scroll">
          <table class="data-table">
            <caption>当前序列的清洗数据</caption>
            <thead><tr><th scope="col">年份</th><th scope="col">数值 {{ selected.dimensions.unit }}</th></tr></thead>
            <tbody><tr v-for="point in selected.points" :key="point.year"><td>{{ point.year }}</td><td>{{ format.format(point.value) }}</td></tr></tbody>
          </table>
        </div>
      </section>
    </Transition>
    <p v-if="loading" class="upload-note" role="status">正在读取数据…</p>
  </div>
</template>
