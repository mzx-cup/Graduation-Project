<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { ChevronLeft, ChevronRight, Pause, Play, RotateCcw } from "lucide-vue-next";
import { registerMap, use } from "echarts/core";
import { MapChart } from "echarts/charts";
import type { EChartsOption } from "echarts";
import { api } from "./api";
import ChartView from "./components/ChartView.vue";
import { useDataStore } from "./store";
import { sourceCatalogUrl } from "./pointDetails";

use([MapChart]);
const store = useDataStore();
const codes = { 重庆: "500000", 北京: "110000", 上海: "310000", 天津: "120000" };
const years = [2020, 2021, 2022, 2023, 2024, 2025];
const groups = ["全体", "城镇", "农村"];
const layers = [
  { key: "income", name: "可支配收入", note: "人均收入", colors: ["#b9e7ff", "#357fe1", "#174180"] },
  { key: "spending", name: "消费支出", note: "人均消费", colors: ["#b7f5df", "#259982", "#15584c"] },
  { key: "gap", name: "城乡收入比", note: "城镇 ÷ 农村", colors: ["#f2cefb", "#ac69d2", "#583980"] },
  { key: "coverage", name: "数据覆盖", note: "已发布收支记录数", colors: ["#ebd9aa", "#d79c37", "#875112"] },
] as const;
type Fact = { year: number; region: string; city: string; indicator: string; population: string; frequency: string; statistic: string; value: number; unit: string; source_url: string };
type Boundary = Parameters<typeof registerMap>[1] & { features: { properties: { name: string } }[] };
const city = ref<keyof typeof codes>("重庆");
const year = ref(2023);
const playing = ref(false);
let playback: ReturnType<typeof setInterval> | undefined;
const population = ref("全体");
const layer = ref<(typeof layers)[number]["key"]>("income");
const facts = ref<Fact[]>([]);
const districts = ref<string[]>([]);
const selected = ref("");
const mapName = ref("");
const loading = ref(true);
const error = ref("");
const search = ref("");
const sort = ref("value");
const missing = ref(true);
const mapRevision = ref(0);
const n = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 2 });
const firstYear = years[0]!, lastYear = years.at(-1)!;
function stepYear(nextYear: number) {
  playing.value = false;
  year.value = Math.min(lastYear, Math.max(firstYear, nextYear));
}
function togglePlayback() {
  if (playing.value) { playing.value = false; return; }
  if (year.value === lastYear) year.value = firstYear;
  playing.value = true;
}
function stopHiddenPlayback() { if (document.hidden) playing.value = false; }
watch(playing, (run) => {
  clearInterval(playback);
  if (!run) return;
  playback = setInterval(() => {
    year.value = Math.min(lastYear, year.value + 1);
    if (year.value === lastYear) playing.value = false;
  }, 1450);
});
watch([city, population, layer], () => { playing.value = false; });
onMounted(() => document.addEventListener("visibilitychange", stopHiddenPlayback));
onBeforeUnmount(() => {
  clearInterval(playback);
  document.removeEventListener("visibilitychange", stopHiddenPlayback);
});
const active = computed(() => layers.find((item) => item.key === layer.value)!);
const lookup = computed(() => {
  const index = new Map<string, Fact[]>();
  for (const row of facts.value) {
    const key = row.region + "|" + row.year;
    const list = index.get(key) ?? [];
    list.push(row);
    index.set(key, list);
  }
  return index;
});
function valueAt(region: string, yr: number) {
  const items = lookup.value.get(region + "|" + yr) ?? [];
  if (layer.value === "coverage") return { value: items.length || null, unit: "条", source: "" };
  if (layer.value === "gap") {
    const income = items.filter((item) => item.indicator === "可支配收入");
    const urban = income.find((item) => item.population === "城镇");
    const rural = income.find((item) => item.population === "农村");
    return { value: urban && rural && rural.value > 0 && urban.unit === rural.unit ? urban.value / rural.value : null, unit: "倍", source: "" };
  }
  const row = items.find((item) => item.indicator === active.value.name && item.population === population.value);
  return { value: row?.value ?? null, unit: row?.unit ?? "元/人", source: row?.source_url ?? "" };
}
const colorRange = computed(() => {
  const values = districts.value.flatMap(region => years.map(yr => valueAt(region, yr).value))
    .filter((value): value is number => value !== null);
  return values.length ? {min: Math.min(...values), max: Math.max(...values)} : undefined;
});
const rows = computed(() => {
  const items = districts.value.map((region) => {
    const current = valueAt(region, year.value);
    const past = valueAt(region, year.value - 1).value;
    const detail = lookup.value.get(region + "|" + year.value) ?? [];
    const metric = layer.value === "spending" ? "消费支出" : "可支配收入";
    const groupValue = (group: string) => layer.value === "coverage"
      ? (detail.filter(item => item.population === group).length || null)
      : detail.find(item => item.population === group && item.indicator === metric)?.value ?? null;
    return { region, ...current, past, urban: groupValue("城镇"), rural:groupValue("农村"), change: current.value !== null && past !== null ? current.value - past : null,
       coverage: (lookup.value.get(region + "|" + year.value) ?? []).length };
  });
  const sorted = items.filter((item) => item.value !== null).sort((a, b) => b.value! - a.value!);
  const ranks = new Map(sorted.map((item) => [item.region, 1 + sorted.findIndex((other) => other.value === item.value)]));
  return items.map((item) => ({ ...item, rank: ranks.get(item.region) ?? null }));
});
const available = computed(() => rows.value.filter((row) => row.value !== null));
const summary = computed(() => {
  const values = available.value.map(item=>item.value!);
  return [
    {label:"有值区县",value:values.length},
    {label:"缺测区县",value:districts.value.length-values.length},
    {label:"有值区县简单均值",value:values.length ? n.format(values.reduce((a,b)=>a+b,0)/values.length) : "—"},
    {label:"区县数值范围",value:values.length ? n.format(Math.min(...values))+"—"+n.format(Math.max(...values)) : "—"},
  ];
});
const shown = computed(() => rows.value.filter((row) => (missing.value || row.value !== null) && row.region.includes(search.value.trim()))
  .sort((a, b) => sort.value === "name" ? a.region.localeCompare(b.region, "zh") : (a.rank ?? Infinity) - (b.rank ?? Infinity)));
const focused = computed(() => rows.value.find((item) => item.region === selected.value));
const unit = computed(() => focused.value?.unit ?? available.value[0]?.unit ?? "");
const mapOrigin = computed(() => ({label: "正式发布区县记录 · 行政区边界来自阿里云 DataV",
  url: sourceCatalogUrl(), version: store.dataset?.meta.datasetVersion}));
const desc = computed(() => [city.value, year.value + " 年", active.value.name, layer.value === "income" || layer.value === "spending" ? population.value : ""].filter(Boolean).join(" · "));
function selectRegion(name: string) { if (districts.value.includes(name)) selected.value = name; }
watch([city, () => store.dataset?.meta.datasetVersion], async (_, __, cleanup) => {
  const request = new AbortController();
  cleanup(() => request.abort());
  loading.value = true;
  playing.value = false;
  error.value = "";
  const code = codes[city.value];
  const query = new URLSearchParams({city: city.value, start: "2020", end: "2025", scope: "core", page_size: "200"});
  const read = (page: number) => api<{ items: Fact[]; total: number }>("/api/observations?" + query + "&page=" + page, { signal: request.signal });
  try {
    const [geo, first] = await Promise.all([api<Boundary>("/geo/" + code + ".json", { signal: request.signal }), read(1)]);
    const rest = await Promise.all(Array.from({length: Math.max(0, Math.ceil(first.total / 200) - 1)}, (_, i) => read(i + 2)));
    if (request.signal.aborted) return;
    mapName.value = "district-" + code;
    registerMap(mapName.value, geo);
    districts.value = geo.features.map((f) => f.properties.name);
    facts.value = [first, ...rest].flatMap((page) => page.items).filter((row) =>
      districts.value.includes(row.region) && row.region !== row.city && row.frequency === "annual" &&
      row.statistic === "level" && ["可支配收入", "消费支出"].includes(row.indicator));
    if (!districts.value.includes(selected.value)) selected.value = available.value[0]?.region ?? districts.value[0] ?? "";
  } catch (cause) {
    if (!request.signal.aborted) error.value = (cause as Error).message;
  } finally { if (!request.signal.aborted) loading.value = false; }
}, { immediate: true });

const option = computed<EChartsOption>(() => {
  const min = colorRange.value?.min ?? 0;
  const max = colorRange.value?.max ?? 1;
  const indexed = new Map(rows.value.map((row) => [row.region, row]));
  return {
    tooltip: { trigger: "item", renderMode: "richText", backgroundColor: store.dark ? "#233550" : "#fff",
      textStyle: { color: store.dark ? "#e3ecff" : "#233550" }, formatter: (params) => {
        const p = Array.isArray(params) ? params[0] : params;
        const row = indexed.get(p?.name ?? "");
        return (p?.name ?? "") + "  " + (row?.value != null ? n.format(row.value) + " " + row.unit : "无已发布数据");
      } },
    visualMap: { show: !!colorRange.value, min, max: max > min ? max : min + 1, orient: "horizontal", left: "center", bottom: 5,
      text: ["高", "低"], textStyle: { color: store.dark ? "#cad8ee" : "#455d79" }, inRange: {color: [...active.value.colors]} },
    series: [{ type: "map", map: mapName.value, roam: true, selectedMode: "single", layoutCenter: ["50%", "46%"], layoutSize: "85%",
      itemStyle: { areaColor: store.dark ? "#344358" : "#e0e7ef", borderColor: store.dark ? "#7c92ae" : "#a4bad1" },
      emphasis: { label: { show: true, color: store.dark ? "#fff" : "#17324e" } },
      select: { label: { show: true, color: store.dark ? "#fff" : "#17324e" }, itemStyle: { borderColor: "#35b9f5", borderWidth: 2 } },
      data: rows.value.map((item) => ({ name: item.region, value: item.value ?? undefined, selected: item.region === selected.value })) }],
  };
});
const history = computed<EChartsOption>(() => ({
  tooltip: { trigger: "axis" }, grid: {left: 7, right: 12, bottom: 15, top: 16, containLabel: true},
  xAxis: { type: "category", data: years.map(String) }, yAxis: { type: "value", scale: true },
  series: [{ type: "line", name: active.value.name, data: years.map((yr) => valueAt(selected.value, yr).value), color: "#479efa", symbolSize: 9, connectNulls: false,
    markLine: {symbol: "none", silent: true, lineStyle:{color:"#479efa",opacity:.75}, label:{show:false}, data:[{xAxis:String(year.value)}]} }],
}));
</script>
<template>
  <main class="workspace district-map-page">
    <section class="page-intro district-intro"><div><h1>区县地图</h1><p>按指标看区县分布，点击地图或数据行查看同口径历史。</p></div></section>
    <section class="glass district-panel">
      <div class="district-filters">
        <label>城市<select v-model="city"><option v-for="(_, name) in codes" :key="name">{{ name }}</option></select></label>
        <label>城乡<select v-model="population" :disabled="layer === 'gap' || layer === 'coverage'"><option v-for="group in groups" :key="group">{{ group }}</option></select></label>
      </div>
      <p v-if="error" role="alert">地图数据读取失败。{{ error }}</p>
      <p v-else-if="loading" role="status">正在加载区县边界和指标…</p>
      <template v-else>
        <section class="district-timeline" aria-label="年份回放">
          <div class="timeline-lead"><div><h2>年份回放</h2><small>地图、排名和区县详情同步</small></div>
            <button type="button" class="button primary" :aria-label="playing ? '暂停回放' : '播放年份'" @click="togglePlayback">
              <Pause v-if="playing" :size="16"/><Play v-else :size="16"/>{{playing ? '暂停' : '播放'}}
            </button>
          </div>
          <div class="timeline-track">
            <input type="range" :min="firstYear" :max="lastYear" :value="year" step="1" aria-label="地图年份"
              :aria-valuetext="year + ' 年'" @input="stepYear(Number(($event.target as HTMLInputElement).value))" />
            <div class="timeline-ticks"><button v-for="yr in years" :key="yr" type="button" :aria-pressed="yr === year" @click="stepYear(yr)">{{yr}}</button></div>
          </div>
          <div class="timeline-step">
            <button class="icon-button" type="button" aria-label="回放起点" @click="stepYear(firstYear)"><RotateCcw :size="15"/></button>
            <button class="icon-button" type="button" aria-label="上一年" :disabled="year === firstYear" @click="stepYear(year - 1)"><ChevronLeft :size="16"/></button>
            <strong><Transition name="research-reveal"><span :key="year">{{year}}</span></Transition></strong>
            <button class="icon-button" type="button" aria-label="下一年" :disabled="year === lastYear" @click="stepYear(year + 1)"><ChevronRight :size="16"/></button>
          </div>
        </section>
        <div class="district-layout">
          <aside class="district-layers"><h2>数据图层</h2>
            <button v-for="item in layers" :key="item.key" type="button" :aria-pressed="item.key === layer" @click="layer = item.key">
              <i :style="{background: item.colors[1]}"></i><span>{{ item.name }}<small>{{ item.note }}</small></span>
            </button>
            <p>{{ available.length }} / {{ districts.length }} 个区县有值</p><small>灰色表示当前图层缺测。</small>
            <small v-if="colorRange" class="district-scale">{{firstYear}}—{{lastYear}} 色标<br />{{n.format(colorRange.min)}}–{{n.format(colorRange.max)}} {{unit}}</small>
            <button class="district-reset" type="button" @click="mapRevision++">恢复地图视图</button>
          </aside>
          <div class="district-map-stage"><p class="district-coverage">{{ desc }}</p>
            <ChartView :key="mapName + mapRevision" :drill="false" class="district-chart" :option="option" :label="city + active.name + '区县地图'" :context="desc" :origin="mapOrigin" :unit="unit" @select="selectRegion" />
          </div>
          <aside class="district-detail"><h2>{{ selected || "区县详情" }}</h2>
            <label>选择区县<select v-model="selected"><option v-for="region in districts" :key="region">{{ region }}</option></select></label>
            <div class="district-value-slot"><Transition name="research-reveal"><p :key="year + ':' + selected + ':' + layer + ':' + population" class="district-value">{{ focused?.value != null ? n.format(focused.value) + ' ' + focused.unit : '当前年份缺测' }}</p></Transition></div>
            <p v-if="focused?.rank">当前筛选排名 {{ focused.rank }} / {{ available.length }}</p>
            <template v-if="selected && years.some(yr => valueAt(selected, yr).value !== null)">
              <h3>历年观测</h3>
              <ChartView class="district-history" :option="history" :label="selected + active.name + '历史'" :context="city + ' · ' + selected + ' · ' + (layer === 'income' || layer === 'spending' ? population + ' · ' : '') + '2020—2025 · 回放至 ' + year" :unit="unit" />
            </template><p v-else>当前图层暂无该区县可用的年度序列。</p>
          </aside>
        </div>
        <p class="district-source">边界来自阿里云 DataV GeoAtlas。收入与消费来自正式发布的事实表，覆盖图按收支记录数着色。</p>
        <section class="district-results"><h2>区县数据明细</h2>
          <dl class="district-stats"><div v-for="item in summary" :key="item.label"><dt>{{ item.label }}</dt><dd>{{ item.value }}</dd></div></dl>
          <div class="district-filters"><label>搜索区县<input v-model="search" placeholder="输入名称" /></label>
            <label>排序<select v-model="sort"><option value="value">数值从高到低</option><option value="name">区县名称</option></select></label>
            <label class="district-check"><input type="checkbox" v-model="missing" />包含缺测</label></div>
          <div class="table-scroll"><table class="data-table">
            <thead><tr><th>区县</th><th>排名</th><th>本年</th><th>上年</th><th>较上年变化</th><th>{{ layer === "coverage" ? "城镇记录" : "城镇值" }}</th><th>{{ layer === "coverage" ? "农村记录" : "农村值" }}</th><th>本年收支记录</th><th>官方来源</th></tr></thead>
            <tbody><tr v-for="row in shown" :key="row.region" :class="{ 'district-selected': row.region === selected }">
              <td><button class="text-link district-name" type="button" @click="selectRegion(row.region)">{{ row.region }}</button></td><td>{{ row.rank ?? '—' }}</td>
              <td>{{ row.value == null ? '缺测' : n.format(row.value) + ' ' + row.unit }}</td><td>{{ row.past == null ? '—' : n.format(row.past) }}</td>
              <td>{{ row.change == null ? '—' : (row.change > 0 ? '+' : '') + n.format(row.change) }}</td>
              <td>{{ row.urban == null ? "—" : n.format(row.urban) }}</td><td>{{ row.rural == null ? "—" : n.format(row.rural) }}</td><td>{{ row.coverage }}</td><td><a v-if="row.source" class="text-link" :href="row.source" target="_blank" rel="noopener noreferrer">查看原件</a><span v-else>—</span></td>
            </tr><tr v-if="!shown.length"><td colspan="9">当前筛选下没有匹配的区县。</td></tr></tbody>
          </table></div>
        </section>
      </template>
    </section>
  </main>
</template>
