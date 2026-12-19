<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { ArrowUpDown, ChevronLeft, ChevronRight, Info, MapPinOff, Pause, Play, RotateCcw, Search, Sparkles, X } from "lucide-vue-next";
import { registerMap, use } from "echarts/core";
import { MapChart } from "echarts/charts";
import type { EChartsOption } from "echarts";
import { api } from "./api";
import ChartView from "./components/ChartView.vue";
import { useDataStore } from "./store";
import { sourceCatalogUrl } from "./pointDetails";
import {
  alignFacts, bestCoverageYear, coverageByYear, indexFacts, preferCoverageYear, valueAt as metricAt,
  type DistrictFact, type MapLayer,
} from "./domain/districtMap";

use([MapChart]);
const store = useDataStore();
const codes = { 重庆: "500000", 北京: "110000", 上海: "310000", 天津: "120000" };
const years = Array.from({ length: 13 }, (_, index) => 2013 + index);
const groups = ["全体", "城镇", "农村"];
const layers = [
  { key: "income", name: "可支配收入", note: "人均收入", colors: ["#b9e7ff", "#357fe1", "#174180"] },
  { key: "spending", name: "消费支出", note: "人均消费", colors: ["#b7f5df", "#259982", "#15584c"] },
  { key: "gap", name: "城乡收入比", note: "城镇 ÷ 农村", colors: ["#f2cefb", "#ac69d2", "#583980"] },
  { key: "coverage", name: "数据覆盖", note: "已发布收支记录数", colors: ["#ebd9aa", "#d79c37", "#875112"] },
] as const;
type Fact = DistrictFact;
type Boundary = Parameters<typeof registerMap>[1] & { features: { properties: { name: string } }[] };
const city = ref<keyof typeof codes>("重庆");
const year = ref(2023);
const playing = ref(false);
let playback: ReturnType<typeof setInterval> | undefined;
const population = ref("全体");
const layer = ref<MapLayer>("income");
const facts = ref<Fact[]>([]);
const districts = ref<string[]>([]);
const aliasesUsed = ref<Record<string, string>>({});
const excludedRegions = ref<string[]>([]);
const selected = ref("");
const mapName = ref("");
const loading = ref(true);
const error = ref("");
const search = ref("");
const sort = ref("value");
const missing = ref(true);
const mapRevision = ref(0);
const reload = ref(0);
const notice = ref("");
const n = new Intl.NumberFormat("zh-CN", { maximumFractionDigits: 2 });
const firstYear = years[0]!, lastYear = years.at(-1)!;
const active = computed(() => layers.find((item) => item.key === layer.value)!);
const lookup = computed(() => indexFacts(facts.value));

function stepYear(nextYear: number) {
  playing.value = false;
  notice.value = "";
  year.value = Math.min(lastYear, Math.max(firstYear, nextYear));
}
function togglePlayback() {
  notice.value = "";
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
onMounted(() => document.addEventListener("visibilitychange", stopHiddenPlayback));
onBeforeUnmount(() => {
  clearInterval(playback);
  document.removeEventListener("visibilitychange", stopHiddenPlayback);
});

function valueAt(region: string, yr: number) {
  return metricAt(lookup.value, region, yr, layer.value, population.value);
}
const yearCoverage = computed(() => coverageByYear(lookup.value, districts.value, years, layer.value, population.value));
const bestCoverage = computed(() => bestCoverageYear(yearCoverage.value));
const currentCoverage = computed(() => yearCoverage.value.find((item) => item.year === year.value)?.count ?? 0);
const recommendation = computed(() => {
  const best = bestCoverage.value;
  return best && best.year !== year.value && best.count > currentCoverage.value ? best : null;
});
function jumpBestYear() {
  const best = bestCoverage.value;
  if (!best || !districts.value.length) return;
  playing.value = false;
  year.value = best.year;
  notice.value = `已定位到覆盖最高的 ${best.year} 年 · ${best.count}/${districts.value.length} 个区县有值`;
}
function preferCoverage() {
  if (!districts.value.length) return;
  const target = preferCoverageYear(yearCoverage.value, year.value, districts.value.length);
  if (target) {
    year.value = target.year;
    notice.value = `当前年份数据较稀疏，已自动定位到 ${target.year} 年 · ${target.count}/${districts.value.length} 个区县有值`;
  }
}
const layerCounts = computed(() => {
  const result: Record<MapLayer, number> = { income: 0, spending: 0, gap: 0, coverage: 0 };
  for (const item of layers) result[item.key] = districts.value.filter((region) => metricAt(lookup.value, region, year.value, item.key, population.value).value !== null).length;
  return result;
});
function layerShare(key: MapLayer) {
  return districts.value.length ? Math.round(layerCounts.value[key] / districts.value.length * 100) : 0;
}
watch([layer, population], () => {
  playing.value = false;
  notice.value = "";
  preferCoverage();
});
function selectRegion(name: string) { if (districts.value.includes(name)) selected.value = name; }

const colorRange = computed(() => {
  const values = districts.value.flatMap(region => years.map(yr => valueAt(region, yr).value)).filter((value): value is number => value !== null);
  return values.length ? { min: Math.min(...values), max: Math.max(...values) } : undefined;
});
const rows = computed(() => {
  const items = districts.value.map((region) => {
    const current = valueAt(region, year.value);
    const past = year.value > firstYear ? valueAt(region, year.value - 1).value : null;
    const detail = lookup.value.get(region + "|" + year.value) ?? [];
    const observedYears = years.filter((yr) => valueAt(region, yr).value !== null);
    const metric = layer.value === "spending" ? "消费支出" : "可支配收入";
    const groupValue = (group: string) => layer.value === "coverage"
      ? (detail.filter(item => item.population === group).length || null)
      : detail.find(item => item.population === group && item.indicator === metric)?.value ?? null;
    const reason = current.value !== null ? "" : observedYears.length
      ? `本年缺测 · 另有 ${observedYears.length} 个年份有值`
      : "当前图层暂无已发布年度记录";
    return {
      region, ...current, past, urban: groupValue("城镇"), rural: groupValue("农村"), coverage: detail.length,
      change: current.value !== null && past !== null ? current.value - past : null, observed: observedYears.length, reason,
    };
  });
  const sorted = items.filter((item) => item.value !== null).sort((a, b) => b.value! - a.value!);
  const ranks = new Map(sorted.map((item) => [item.region, 1 + sorted.findIndex((other) => other.value === item.value)]));
  return items.map((item) => ({ ...item, rank: ranks.get(item.region) ?? null }));
});
const available = computed(() => rows.value.filter((row) => row.value !== null));
const summary = computed(() => {
  const values = available.value.map(item => item.value!);
  return [
    { label: "有值区县", value: `${values.length} / ${districts.value.length}` },
    { label: "缺测区县", value: districts.value.length - values.length },
    { label: "有值区县简单均值", value: values.length ? n.format(values.reduce((a, b) => a + b, 0) / values.length) : "—" },
    { label: "区县数值范围", value: values.length ? n.format(Math.min(...values)) + "—" + n.format(Math.max(...values)) : "—" },
  ];
});
const shown = computed(() => rows.value.filter((row) => (missing.value || row.value !== null) && row.region.includes(search.value.trim()))
  .sort((a, b) => sort.value === "name" ? a.region.localeCompare(b.region, "zh") : (a.rank ?? Infinity) - (b.rank ?? Infinity)));
const focused = computed(() => rows.value.find((item) => item.region === selected.value));
const unit = computed(() => focused.value?.unit ?? available.value[0]?.unit ?? "");
const focusedAlias = computed(() => Object.entries(aliasesUsed.value).filter(([, name]) => name === selected.value).map(([alias]) => alias));
const aliasSummary = computed(() => Object.entries(aliasesUsed.value).map(([alias, name]) => `${alias}→${name}`).join("、"));
const excludedSummary = computed(() => excludedRegions.value.filter((name) => ![city.value, city.value + "市"].includes(name)).join("、"));
const hasHistory = computed(() => !!selected.value && years.some((yr) => valueAt(selected.value, yr).value !== null));
const mapOrigin = computed(() => ({
  label: "正式发布区县记录 · 行政区边界来自阿里云 DataV",
  url: sourceCatalogUrl(), version: store.dataset?.meta.datasetVersion,
}));
const desc = computed(() => [city.value, year.value + " 年", active.value.name, layer.value === "income" || layer.value === "spending" ? population.value : ""].filter(Boolean).join(" · "));
const emptyHint = computed(() => {
  if (available.value.length || loading.value || error.value) return "";
  if (city.value === "上海") return "正式发布库暂无该市市级以下的年度区县收支记录，地图无法着色。可切换至其他城市，或查看下方明细与来源说明。";
  if (layer.value === "gap") return "城乡收入比需要同一年同时具备城镇与农村可支配收入记录，当前年份暂不满足。";
  return "当前年份与分组下暂无可发布的区县数值，试试下方覆盖更高的年份或切换图层。";
});

watch([city, reload, () => store.dataset?.meta.datasetVersion], async (_, __, cleanup) => {
  const request = new AbortController();
  cleanup(() => request.abort());
  loading.value = true;
  playing.value = false;
  error.value = "";
  notice.value = "";
  const cityName = city.value;
  const code = codes[cityName];
  const query = new URLSearchParams({ city: cityName, start: String(firstYear), end: String(lastYear), scope: "core", page_size: "200" });
  const read = (page: number) => api<{ items: Fact[]; total: number }>("/api/observations?" + query + "&page=" + page, { signal: request.signal });
  try {
    const [geo, first] = await Promise.all([api<Boundary>("/geo/" + code + ".json", { signal: request.signal }), read(1)]);
    const rest = await Promise.all(Array.from({ length: Math.max(0, Math.ceil(first.total / 200) - 1) }, (_, i) => read(i + 2)));
    if (request.signal.aborted) return;
    const boundaries = geo.features.map((f) => f.properties.name);
    const raw = [first, ...rest].flatMap((page) => page.items).filter((row) =>
      row.city === cityName && row.region !== cityName && row.frequency === "annual" &&
      row.statistic === "level" && ["可支配收入", "消费支出"].includes(row.indicator));
    const aligned = alignFacts(raw, cityName, boundaries);
    mapName.value = "district-" + code;
    registerMap(mapName.value, geo);
    districts.value = boundaries;
    facts.value = aligned.items;
    aliasesUsed.value = aligned.aliases;
    excludedRegions.value = aligned.excluded;
    selected.value = districts.value.includes(selected.value) ? selected.value : "";
    preferCoverage();
    if (!selected.value) {
      const firstWithValue = rows.value.find((row) => row.value !== null);
      selected.value = firstWithValue?.region ?? districts.value[0] ?? "";
    }
  } catch (cause) {
    if (!request.signal.aborted) error.value = (cause as Error).message;
  } finally { if (!request.signal.aborted) loading.value = false; }
}, { immediate: true });

const option = computed<EChartsOption>(() => {
  const min = colorRange.value?.min ?? 0;
  const max = colorRange.value?.max ?? 1;
  const indexed = new Map(rows.value.map((row) => [row.region, row]));
  const dark = store.dark;
  const missingArea = dark ? "#2a3a52" : "#dfe6f0";
  return {
    animationDuration: 520,
    animationDurationUpdate: 360,
    animationEasing: "cubicOut",
    animationEasingUpdate: "cubicOut",
    tooltip: {
      trigger: "item", renderMode: "richText", confine: true, transitionDuration: 0.18,
      backgroundColor: dark ? "#21324e" : "#ffffff", borderColor: dark ? "rgba(160,184,224,.22)" : "rgba(63,99,153,.16)", borderWidth: 1, padding: [9, 12],
      textStyle: { color: dark ? "#e6efff" : "#22334c", fontSize: 12 },
      extraCssText: "border-radius:12px;box-shadow:0 10px 28px rgba(23,48,88,.16);",
      formatter: (params) => {
        const p = Array.isArray(params) ? params[0] : params;
        const row = indexed.get(p?.name ?? "");
        if (!row) return p?.name ?? "";
        return row.value != null
          ? `{name|${p.name}}\n{value|${n.format(row.value)}}\n{meta|${row.unit} · ${year.value} 年${row.rank ? " · 第 " + row.rank + " 位" : ""}}`
          : `{name|${p.name}}\n{empty|本年缺测}\n{meta|${row.reason}}`;
      },
      rich: {
        name: { color: dark ? "#f1f6ff" : "#172b48", fontWeight: 700, fontSize: 13, lineHeight: 21 },
        value: { color: dark ? "#8fc3ff" : "#2f6fe0", fontWeight: 700, fontSize: 18, lineHeight: 26 },
        empty: { color: dark ? "#9fb1cc" : "#66778f", fontWeight: 600, lineHeight: 21 },
        meta: { color: dark ? "#a9b9d3" : "#6a7c95", fontSize: 11, lineHeight: 18 },
      },
    },
    visualMap: {
      show: !!colorRange.value, min, max: max > min ? max : min + 1, orient: "horizontal", left: "center", bottom: 6,
      itemWidth: 11, itemHeight: 132, calculable: false, text: ["高", "低"], textGap: 9, precision: 1,
      textStyle: { color: dark ? "#c7d7ef" : "#50647f", fontSize: 11 },
      inRange: { color: [...active.value.colors] }, hoverLink: true,
    },
    series: [{
      type: "map", map: mapName.value, roam: true, scaleLimit: { min: 0.85, max: 4 }, selectedMode: "single",
      layoutCenter: ["50%", "46%"], layoutSize: "86%", nameProperty: "name",
      itemStyle: { areaColor: missingArea, borderColor: dark ? "rgba(160,184,220,.42)" : "#ffffff", borderWidth: 1.1, shadowBlur: 6, shadowColor: dark ? "rgba(4,12,26,.24)" : "rgba(47,79,132,.10)" },
      emphasis: {
        label: { show: true, color: dark ? "#f6faff" : "#13294a", fontSize: 12, fontWeight: 700 },
        itemStyle: { areaColor: dark ? "#436086" : "#c8dcff", borderColor: dark ? "#d6e7ff" : "#ffffff", borderWidth: 1.8, shadowBlur: 14, shadowColor: dark ? "rgba(4,12,26,.3)" : "rgba(47,111,224,.24)" },
      },
      select: {
        label: { show: true, color: dark ? "#f6faff" : "#13294a", fontSize: 12, fontWeight: 700 },
        itemStyle: { borderColor: "#3e9df5", borderWidth: 2.2, shadowBlur: 16, shadowColor: "rgba(49,144,238,.36)" },
      },
      blur: { itemStyle: { opacity: 0.55 }, label: { show: false } },
      data: rows.value.map((item) => ({ name: item.region, value: item.value ?? undefined, selected: item.region === selected.value })),
    }],
  };
});
const history = computed<EChartsOption>(() => ({
  tooltip: { trigger: "axis" }, grid: { left: 7, right: 12, bottom: 15, top: 16, containLabel: true },
  xAxis: { type: "category", data: years.map(String) }, yAxis: { type: "value", scale: true },
  series: [{
    type: "line", name: active.value.name, data: years.map((yr) => valueAt(selected.value, yr).value), color: "#479efa", symbolSize: 8, connectNulls: false,
    lineStyle: { width: 2.2 }, itemStyle: { borderWidth: 1.5, borderColor: store.dark ? "#172840" : "#ffffff" },
    areaStyle: { color: "rgba(71,158,250,.10)" },
    markLine: { symbol: "none", silent: true, lineStyle: { color: "#479efa", opacity: .65, type: "dashed" }, label: { show: false }, data: [{ xAxis: String(year.value) }] },
  }],
}));
</script>

<template>
  <main class="workspace district-map-page">
    <section class="page-intro district-intro">
      <div>
        <span class="district-eyebrow"><Sparkles :size="13" /> 区县年度收支 · 2013—2025</span>
        <h1>区县地图</h1>
        <p>按指标看区县分布，点击地图或数据行查看同口径历史。灰色区域表示当前图层暂无已发布数值。</p>
      </div>
    </section>
    <section class="glass district-panel">
      <div class="district-toolbar">
        <div class="district-filters">
          <label>城市
            <select v-model="city" :disabled="loading">
              <option v-for="(_, name) in codes" :key="name" :value="name">{{ name }}</option>
            </select>
          </label>
          <label>城乡
            <select v-model="population" :disabled="loading || layer === 'gap' || layer === 'coverage'">
              <option v-for="group in groups" :key="group" :value="group">{{ group }}</option>
            </select>
          </label>
        </div>
        <div v-if="!loading && !error" class="district-status" role="status">
          <span class="district-live-dot"></span>
          <span><b>{{ available.length }}</b> / {{ districts.length }} 个区县有值</span>
          <small>{{ desc }}</small>
        </div>
      </div>

      <div v-if="error" class="district-error" role="alert">
        <MapPinOff :size="22" />
        <div><strong>地图数据读取失败</strong><p>{{ error }}</p></div>
        <button type="button" class="button" @click="reload++">重试</button>
      </div>

      <div v-else-if="loading" class="district-skeleton" role="status" aria-live="polite">
        <span class="sr-only">正在加载区县边界和指标…</span>
        <div class="dm-skeleton skeleton-timeline"></div>
        <div class="district-layout">
          <aside class="dm-skeleton skeleton-side"><i></i><i></i><i></i><i></i></aside>
          <div class="dm-skeleton skeleton-map"><span class="skeleton-ring"></span><span class="skeleton-ring delay"></span><small><Sparkles :size="13" /> 正在加载区县边界与指标…</small></div>
          <aside class="dm-skeleton skeleton-detail"><i></i><i></i><i></i></aside>
        </div>
      </div>

      <div v-else class="district-view">
        <section class="district-timeline" aria-label="年份回放">
          <div class="timeline-lead">
            <div><h2>年份回放</h2><small>地图、排名和区县详情同步</small></div>
            <button type="button" class="button primary" :aria-label="playing ? '暂停回放' : '播放年份'" @click="togglePlayback">
              <Pause v-if="playing" :size="16" /><Play v-else :size="16" />{{ playing ? '暂停' : '播放' }}
            </button>
          </div>
          <div class="timeline-track">
            <input type="range" :min="firstYear" :max="lastYear" :value="year" step="1" aria-label="地图年份" :aria-valuetext="year + ' 年'"
              @input="stepYear(Number(($event.target as HTMLInputElement).value))" />
            <div class="timeline-ticks">
              <button v-for="item in yearCoverage" :key="item.year" type="button" :aria-pressed="item.year === year"
                :aria-label="item.year + ' 年，' + item.count + '/' + item.total + ' 个区县有值'" :title="item.year + ' 年 · ' + item.count + '/' + item.total + ' 个区县有值'"
                @click="stepYear(item.year)">
                <span>{{ item.year }}</span>
                <i class="tick-bar"><b :style="{ width: (item.total ? item.count / item.total * 100 : 0) + '%' }"></b></i>
              </button>
            </div>
          </div>
          <div class="timeline-step">
            <button class="icon-button" type="button" aria-label="回放起点" @click="stepYear(firstYear)"><RotateCcw :size="15" /></button>
            <button class="icon-button" type="button" aria-label="上一年" :disabled="year === firstYear" @click="stepYear(year - 1)"><ChevronLeft :size="16" /></button>
            <strong><Transition name="year-flip" mode="out-in"><span :key="year" class="year-number">{{ year }}</span></Transition></strong>
            <button class="icon-button" type="button" aria-label="下一年" :disabled="year === lastYear" @click="stepYear(year + 1)"><ChevronRight :size="16" /></button>
          </div>
        </section>

        <div class="district-insights">
          <Transition name="hint-slide">
            <p v-if="notice" class="district-notice" role="status"><Sparkles :size="14" /><span>{{ notice }}</span><button type="button" aria-label="关闭提示" @click="notice = ''"><X :size="13" /></button></p>
          </Transition>
          <p v-if="!notice && recommendation" class="district-recommend">
            <span>当前覆盖 {{ currentCoverage }}/{{ districts.length }}，{{ recommendation.year }} 年有 {{ recommendation.count }} 个区县有值。</span>
            <button type="button" @click="jumpBestYear">定位到 {{ recommendation.year }} 年 <ChevronRight :size="13" /></button>
          </p>
        </div>

        <div class="district-layout">
          <aside class="district-layers">
            <h2>数据图层</h2>
            <button v-for="item in layers" :key="item.key" type="button" :aria-pressed="item.key === layer" @click="layer = item.key">
              <i :style="{ background: item.colors[1] }"></i>
              <span>{{ item.name }}<small>{{ item.note }}</small>
                <em class="layer-meter"><b :style="{ width: layerShare(item.key) + '%', background: item.colors[1] }"></b></em>
              </span>
              <em class="layer-count">{{ layerCounts[item.key] }}<small>/{{ districts.length }}</small></em>
            </button>
            <p><b>{{ available.length }}</b> / {{ districts.length }} 个区县有值</p>
            <small>灰色表示当前图层缺测，未用 0 或推算值填补。</small>
            <small v-if="colorRange" class="district-scale">全区县 {{ firstYear }}—{{ lastYear }} 色标<br />{{ n.format(colorRange.min) }}–{{ n.format(colorRange.max) }} {{ unit }}</small>
            <button class="district-reset" type="button" @click="mapRevision++"><RotateCcw :size="14" /> 恢复地图视图</button>
          </aside>

          <div class="district-map-stage">
            <p class="district-coverage">{{ desc }}</p>
            <div class="district-chart-wrap">
              <ChartView :key="mapName + mapRevision" :drill="false" class="district-chart" :option="option"
                :label="city + active.name + '区县地图'" :context="desc" :origin="mapOrigin" :unit="unit" @select="selectRegion" />
              <Transition name="empty-fade">
                <div v-if="!available.length" class="district-empty" role="status">
                  <span class="empty-icon"><MapPinOff :size="25" /></span>
                  <strong>{{ city }} · {{ active.name }} 暂无可着色的区县</strong>
                  <p>{{ emptyHint }}</p>
                  <div class="empty-actions">
                    <button v-if="recommendation" type="button" class="button primary" @click="jumpBestYear">跳到 {{ recommendation.year }} 年</button>
                    <button v-if="city !== '重庆'" type="button" class="button" @click="city = '重庆'">查看重庆</button>
                    <button v-if="layer !== 'coverage'" type="button" class="button" @click="layer = 'coverage'">查看数据覆盖</button>
                  </div>
                </div>
              </Transition>
            </div>
            <p v-if="available.length && available.length * 2 < districts.length" class="district-sparse-hint">
              <Info :size="14" /><span>本年份仅 {{ available.length }}/{{ districts.length }} 个区县有值，地图以灰色保留缺测。</span>
            </p>
          </div>

          <aside class="district-detail">
            <div class="detail-head">
              <div><small>当前区县</small><h2>{{ selected || "区县详情" }}</h2></div>
              <span v-if="focused" class="value-badge" :class="{ missing: focused.value == null }">{{ focused.value != null ? '已发布' : '缺测' }}</span>
            </div>
            <label>选择区县
              <select v-model="selected"><option v-for="region in districts" :key="region" :value="region">{{ region }}</option></select>
            </label>
            <div class="district-value-slot">
              <Transition name="value-pop" mode="out-in">
                <div :key="year + ':' + selected + ':' + layer + ':' + population" class="district-value-card">
                  <small>{{ year }} 年 · {{ active.name }}{{ layer === 'income' || layer === 'spending' ? ' · ' + population : '' }}</small>
                  <p class="district-value" :class="{ missing: focused?.value == null }">{{ focused?.value != null ? n.format(focused.value) : '暂无数据' }}<em v-if="focused?.value != null">{{ focused.unit }}</em></p>
                  <span v-if="focused?.value == null" class="value-reason">{{ focused?.reason }}</span>
                </div>
              </Transition>
            </div>
            <div v-if="focused?.rank" class="detail-rank"><span>当前筛选排名</span><b>{{ focused.rank }} <small>/ {{ available.length }}</small></b></div>
            <p v-if="focusedAlias.length" class="detail-alias"><Info :size="12" /> 已归并历史区县名：{{ focusedAlias.join("、") }}</p>
            <template v-if="hasHistory">
              <div class="detail-section-title"><h3>历年观测</h3><span>{{ focused?.observed ?? 0 }} / {{ years.length }} 年有值</span></div>
              <ChartView class="district-history" :option="history" :label="selected + active.name + '历史'"
                :context="city + ' · ' + selected + ' · ' + (layer === 'income' || layer === 'spending' ? population + ' · ' : '') + firstYear + '—' + lastYear + ' · 回放至 ' + year" :unit="unit" />
            </template>
            <div v-else class="detail-no-history">
              <MapPinOff :size="18" /><span>当前图层暂无该区县可用的年度序列。</span>
            </div>
          </aside>
        </div>

        <p class="district-source">
          边界来自阿里云 DataV GeoAtlas。收入与消费来自正式发布的事实表，覆盖图按已发布收支记录数着色。
          <template v-if="aliasSummary">历史简称已按行政区归并：{{ aliasSummary }}。</template>
          <template v-if="excludedSummary">非标准行政单元或口径不同的记录（{{ excludedSummary }}）不计入地图色块，但仍保留在事实库中。</template>
        </p>

        <section class="district-results">
          <div class="results-head">
            <div><span class="district-eyebrow">区县明细</span><h2>区县数据明细</h2></div>
            <small>点击区县名称可在地图和详情中定位</small>
          </div>
          <dl class="district-stats"><div v-for="item in summary" :key="item.label"><dt>{{ item.label }}</dt><dd>{{ item.value }}</dd></div></dl>
          <div class="district-filters result-filters">
            <label class="district-search"><span>搜索区县</span><span class="search-field"><Search :size="14" /><input v-model="search" placeholder="输入区县名称" /></span></label>
            <label class="district-sort"><span>排序</span>
              <span class="select-with-icon"><ArrowUpDown :size="13" /><select v-model="sort"><option value="value">数值从高到低</option><option value="name">区县名称</option></select></span>
            </label>
            <label class="district-check"><input type="checkbox" v-model="missing" /><span>包含缺测</span></label>
            <span class="result-count">显示 {{ shown.length }} / {{ rows.length }} 个区县</span>
          </div>
          <div class="table-scroll">
            <table class="data-table district-table">
              <thead><tr><th>区县</th><th>排名</th><th>本年</th><th>上年</th><th>较上年变化</th><th>{{ layer === "coverage" ? "城镇记录" : "城镇值" }}</th><th>{{ layer === "coverage" ? "农村记录" : "农村值" }}</th><th>本年收支记录</th><th>官方来源</th></tr></thead>
              <tbody>
                <tr v-for="row in shown" :key="row.region" :class="{ 'district-selected': row.region === selected, 'district-row-missing': row.value == null }">
                  <td><button class="text-link district-name" type="button" @click="selectRegion(row.region)">{{ row.region }}</button></td>
                  <td>{{ row.rank ?? '—' }}</td>
                  <td><span v-if="row.value == null" class="cell-missing">缺测</span><template v-else>{{ n.format(row.value) }} <small class="cell-unit">{{ row.unit }}</small></template></td>
                  <td>{{ row.past == null ? '—' : n.format(row.past) }}</td>
                  <td :class="{ 'cell-up': (row.change ?? 0) > 0, 'cell-down': (row.change ?? 0) < 0 }">{{ row.change == null ? '—' : (row.change > 0 ? '+' : '') + n.format(row.change) }}</td>
                  <td>{{ row.urban == null ? "—" : n.format(row.urban) }}</td>
                  <td>{{ row.rural == null ? "—" : n.format(row.rural) }}</td>
                  <td>{{ row.coverage }}</td>
                  <td><a v-if="row.source" class="text-link source-link" :href="row.source" target="_blank" rel="noopener noreferrer">查看原件</a><span v-else>—</span></td>
                </tr>
                <tr v-if="!shown.length"><td colspan="9" class="table-empty">当前筛选下没有匹配的区县。</td></tr>
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </section>
  </main>
</template>

<style scoped lang="scss">
.district-map-page {
  --dm-panel: color-mix(in srgb, var(--glass-strong) 78%, transparent);
  --dm-border: color-mix(in srgb, var(--text) 11%, transparent);
  --dm-soft: color-mix(in srgb, var(--blue) 8%, var(--input));
  --dm-shadow: 0 18px 46px color-mix(in srgb, #1b3764 12%, transparent);
  display: grid;
  gap: 14px;
  .district-intro {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    p { max-width: 680px; }
  }
  .district-eyebrow {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    margin-bottom: 7px;
    color: var(--blue);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: .07em;
  }
  .district-panel {
    display: grid;
    gap: 13px;
    border: 1px solid var(--dm-border);
    border-radius: 24px;
    padding: clamp(13px, 2.2vw, 24px);
    background:
      radial-gradient(ellipse at 0% 0%, color-mix(in srgb, var(--blue) 11%, transparent), transparent 42%),
      radial-gradient(ellipse at 100% 0%, color-mix(in srgb, #8b6de6 8%, transparent), transparent 38%),
      var(--dm-panel);
    box-shadow: var(--dm-shadow);
    backdrop-filter: blur(20px) saturate(140%);
    min-width: 0;
  }
  .district-toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    justify-content: space-between;
    gap: 10px 18px;
  }
  .district-filters {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: 10px 14px;
    label { display: grid; gap: 5px; color: var(--secondary); font-size: 11px; font-weight: 600; }
    select { min-width: 112px; }
  }
  select, input:not([type="checkbox"]) {
    color: var(--text);
    background: var(--input);
    border: 1px solid var(--dm-border);
    border-radius: 10px;
    transition: border-color 180ms ease, box-shadow 200ms ease, background 200ms ease;
    &:focus-visible { outline: none; border-color: var(--blue); box-shadow: 0 0 0 3px color-mix(in srgb, var(--blue) 18%, transparent); }
  }
  button { transition: transform 160ms cubic-bezier(.2,.75,.2,1), background 180ms ease, border-color 180ms ease, color 180ms ease, box-shadow 200ms ease, opacity 160ms ease; }
  button:focus-visible, a:focus-visible { outline: 2px solid var(--blue); outline-offset: 2px; border-radius: 8px; }
  .district-status {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 8px;
    padding: 7px 11px;
    border: 1px solid var(--dm-border);
    border-radius: 999px;
    background: color-mix(in srgb, var(--input) 82%, transparent);
    color: var(--secondary);
    font-size: 11px;
    b { color: var(--text); font-size: 13px; }
    small { padding-left: 7px; border-left: 1px solid var(--dm-border); color: var(--secondary); font-size: 10px; }
  }
  .district-live-dot {
    width: 7px; height: 7px; border-radius: 50%; background: #23a982; flex: none;
    box-shadow: 0 0 0 4px color-mix(in srgb, #23a982 14%, transparent);
  }
  .district-error {
    display: flex; align-items: center; gap: 11px; padding: 15px; border-radius: 15px;
    border: 1px solid color-mix(in srgb, #d45d5d 32%, transparent);
    background: color-mix(in srgb, #d45d5d 8%, transparent);
    div { flex: 1; min-width: 0; }
    strong { font-size: 13px; }
    p { margin: 2px 0 0; font-size: 11px; color: var(--secondary); }
  }
  .district-timeline {
    display: grid; grid-template-columns: auto minmax(200px, 1fr) auto; align-items: center; gap: clamp(10px, 2vw, 22px);
    padding: 12px 14px; border: 1px solid var(--dm-border); border-radius: 17px;
    background: linear-gradient(120deg, color-mix(in srgb, var(--blue) 11%, var(--input)), color-mix(in srgb, var(--input) 86%, transparent));
    h2 { margin: 0; font-size: 14px; }
    small { display: block; color: var(--secondary); font-size: 10px; margin-top: 2px; }
  }
  .timeline-lead, .timeline-step { display: flex; align-items: center; gap: 8px; }
  .timeline-lead button { padding: 6px 11px; min-height: 34px; border-radius: 10px; gap: 5px; }
  .timeline-track { display: grid; gap: 6px; min-width: 0; }
  .timeline-track input[type="range"] {
    width: 100%; height: 5px; margin: 0; padding: 0; cursor: pointer; accent-color: var(--blue);
    appearance: none; -webkit-appearance: none; border-radius: 999px;
    background: linear-gradient(90deg, var(--blue), #62a4ff);
    border: none;
    &::-webkit-slider-thumb {
      -webkit-appearance: none; width: 15px; height: 15px; border-radius: 50%; background: #fff; border: 3px solid var(--blue);
      box-shadow: 0 2px 8px color-mix(in srgb, var(--blue) 40%, transparent); cursor: grab;
      transition: transform 160ms ease, box-shadow 180ms ease;
      &:hover { transform: scale(1.12); box-shadow: 0 3px 12px color-mix(in srgb, var(--blue) 50%, transparent); }
      &:active { cursor: grabbing; transform: scale(1.04); }
    }
  }
  .timeline-ticks { display: grid; grid-template-columns: repeat(13, minmax(0, 1fr)); gap: 3px; }
  .timeline-ticks button {
    display: grid; gap: 3px; padding: 3px 1px 2px; border-radius: 6px; border: 1px solid transparent; background: transparent;
    color: var(--secondary); font-size: 9px; font-weight: 600; font-variant-numeric: tabular-nums; line-height: 1.15; text-align: center;
    &:hover { background: var(--dm-soft); color: var(--blue); transform: translateY(-1px); }
    &[aria-pressed="true"] { background: var(--input); border-color: color-mix(in srgb, var(--blue) 24%, transparent); color: var(--blue); font-weight: 800; box-shadow: 0 2px 8px color-mix(in srgb, var(--blue) 12%, transparent); }
  }
  .tick-bar {
    display: block; height: 3px; border-radius: 999px; overflow: hidden;
    background: color-mix(in srgb, var(--text) 9%, transparent);
    b { display: block; height: 100%; min-width: 0; border-radius: inherit; background: color-mix(in srgb, var(--blue) 62%, transparent); transition: width 420ms cubic-bezier(.2,.8,.2,1); }
  }
  .timeline-ticks button[aria-pressed="true"] .tick-bar b { background: var(--blue); }
  .timeline-step {
    strong { display: grid; width: 40px; color: var(--blue); text-align: center; font-variant-numeric: tabular-nums; font-size: 17px; font-weight: 800; }
    .icon-button { width: 30px; height: 30px; padding: 0; border-radius: 9px; &:hover:not(:disabled) { background: var(--dm-soft); color: var(--blue); transform: translateY(-1px); } &:active:not(:disabled) { transform: scale(.94); } }
  }
  .district-insights { display: grid; gap: 6px; min-height: 0; }
  .district-notice, .district-recommend {
    display: flex; flex-wrap: wrap; align-items: center; gap: 7px; margin: 0; padding: 7px 10px; border-radius: 10px; font-size: 11px;
    color: var(--secondary); background: var(--dm-soft); border: 1px solid color-mix(in srgb, var(--blue) 14%, transparent);
  }
  .district-notice {
    color: var(--text);
    > button { margin-left: auto; display: grid; place-items: center; width: 22px; height: 22px; padding: 0; border: none; border-radius: 7px; background: transparent; color: var(--secondary); &:hover { background: var(--input); color: var(--text); } }
  }
  .district-recommend {
    justify-content: space-between;
    button { display: inline-flex; align-items: center; gap: 1px; padding: 0; border: none; background: transparent; color: var(--blue); font-size: 11px; font-weight: 700; &:hover { gap: 3px; } }
  }
  .district-layout { display: grid; grid-template-columns: minmax(154px, .66fr) minmax(300px, 2.5fr) minmax(218px, 1fr); align-items: stretch; gap: 12px; }
  .district-layers, .district-detail, .district-map-stage {
    min-width: 0; border-radius: 18px; border: 1px solid var(--dm-border); padding: 13px;
    background: color-mix(in srgb, var(--input) 76%, transparent);
    box-shadow: inset 0 1px 0 color-mix(in srgb, #fff 22%, transparent);
  }
  .district-layers {
    h2 { font-size: 13px; margin: 0 0 9px; letter-spacing: .01em; }
    > button {
      position: relative; display: flex; width: 100%; align-items: center; gap: 8px; color: var(--text); padding: 9px 8px; margin-bottom: 5px;
      background: transparent; border: 1px solid transparent; border-radius: 12px; text-align: left; font-size: 12px; overflow: hidden;
      > i { width: 9px; height: 9px; border-radius: 50%; flex: none; box-shadow: 0 0 0 3px color-mix(in srgb, var(--blue) 9%, transparent); transition: transform 200ms ease; }
      > span { flex: 1; min-width: 0; display: grid; gap: 1px; font-weight: 650; }
      small { color: var(--secondary); font-size: 10px; font-weight: 400; }
      &:hover { background: var(--dm-soft); border-color: var(--dm-border); transform: translateX(1px); > i { transform: scale(1.15); } }
      &[aria-pressed="true"] { background: linear-gradient(110deg, color-mix(in srgb, var(--blue) 14%, var(--input)), var(--input)); border-color: color-mix(in srgb, var(--blue) 27%, transparent); box-shadow: 0 5px 14px color-mix(in srgb, var(--blue) 10%, transparent); }
      &:active { transform: scale(.985); }
    }
    p { margin: 11px 0 4px; color: var(--secondary); font-size: 11px; b { color: var(--text); font-size: 14px; } }
    > small { display: block; color: var(--secondary); font-size: 10px; line-height: 1.55; }
    .district-reset {
      display: flex; align-items: center; justify-content: center; gap: 5px; width: 100%; margin-top: 9px; padding: 7px 8px; border-radius: 9px;
      border: 1px solid var(--dm-border); background: var(--input); color: var(--blue); font-size: 11px; font-weight: 650;
      &:hover { background: var(--dm-soft); border-color: color-mix(in srgb, var(--blue) 24%, transparent); transform: translateY(-1px); }
      &:active { transform: scale(.98); }
    }
  }
  .layer-meter { display: block; height: 3px; margin-top: 5px; border-radius: 999px; background: color-mix(in srgb, var(--text) 8%, transparent); overflow: hidden; b { display: block; height: 100%; border-radius: inherit; opacity: .7; transition: width 420ms cubic-bezier(.2,.8,.2,1); } }
  .layer-count { flex: none; padding: 3px 6px; border-radius: 7px; background: color-mix(in srgb, var(--text) 5%, transparent); color: var(--text); font-size: 11px; font-weight: 700; font-variant-numeric: tabular-nums; small { display: inline; font-size: 9px; font-weight: 400; color: var(--secondary); } }
  .district-map-stage {
    display: grid; grid-template-rows: auto minmax(0, 1fr) auto; gap: 4px; padding: 12px 10px 8px;
    background: radial-gradient(ellipse at 50% 42%, color-mix(in srgb, var(--blue) 7%, var(--input)), color-mix(in srgb, var(--input) 74%, transparent) 72%);
    position: relative;
  }
  .district-coverage {
    justify-self: center; margin: 0; padding: 5px 11px; border-radius: 999px; border: 1px solid var(--dm-border);
    background: color-mix(in srgb, var(--glass-strong) 74%, transparent); color: var(--secondary); font-size: 11px; font-weight: 650; letter-spacing: .01em;
    white-space: nowrap; max-width: 100%; overflow: hidden; text-overflow: ellipsis;
  }
  .district-chart-wrap { position: relative; min-height: 360px; min-width: 0; }
  .district-chart { height: clamp(360px, 53vh, 540px); }
  .district-chart-wrap :deep(.chart-analysis-tools) { z-index: 4; }
  .district-empty {
    position: absolute; inset: 8% 4% 6%; z-index: 5; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 9px;
    padding: 18px; text-align: center; border-radius: 18px; border: 1px dashed color-mix(in srgb, var(--blue) 28%, var(--dm-border));
    background: color-mix(in srgb, var(--glass-strong) 86%, transparent); backdrop-filter: blur(12px);
    box-shadow: 0 15px 38px color-mix(in srgb, #274a81 12%, transparent);
    .empty-icon { display: grid; place-items: center; width: 48px; height: 48px; border-radius: 15px; color: var(--blue); background: var(--dm-soft); box-shadow: inset 0 1px 0 color-mix(in srgb, #fff 35%, transparent); }
    strong { font-size: 14px; color: var(--text); }
    p { margin: 0; max-width: 420px; color: var(--secondary); font-size: 12px; line-height: 1.65; }
  }
  .empty-actions { display: flex; flex-wrap: wrap; justify-content: center; gap: 7px; margin-top: 3px; .button { padding: 7px 11px; font-size: 11px; border-radius: 9px; display: inline-flex; align-items: center; gap: 5px; &:hover { transform: translateY(-1px); } &:active { transform: scale(.97); } } }
  .district-sparse-hint {
    display: flex; align-items: flex-start; justify-content: center; gap: 5px; margin: 0; padding: 3px 6px;
    color: var(--secondary); font-size: 10px; line-height: 1.5; svg { flex: none; margin-top: 1px; color: var(--blue); }
  }
  .district-detail {
    display: flex; flex-direction: column; gap: 8px;
    label { display: grid; gap: 4px; color: var(--secondary); font-size: 10px; font-weight: 600; }
    select { width: 100%; font-size: 12px; }
    h3 { font-size: 12px; margin: 0; }
    > p { margin: 0; color: var(--secondary); font-size: 11px; }
  }
  .detail-head {
    display: flex; align-items: flex-start; justify-content: space-between; gap: 8px;
    h2 { margin: 1px 0 0; font-size: 17px; line-height: 1.3; overflow-wrap: anywhere; }
    small { color: var(--secondary); font-size: 9px; letter-spacing: .08em; }
  }
  .value-badge { flex: none; margin-top: 2px; padding: 3px 7px; border-radius: 999px; background: color-mix(in srgb, #1e9f7a 12%, transparent); color: #178468; font-size: 9px; font-weight: 700; border: 1px solid color-mix(in srgb, #1e9f7a 18%, transparent); &.missing { background: color-mix(in srgb, var(--secondary) 9%, transparent); color: var(--secondary); border-color: var(--dm-border); } }
  .district-value-slot { display: grid; min-height: 97px; padding: 0; }
  .district-value-card {
    grid-area: 1 / 1; display: grid; align-content: center; gap: 3px; padding: 10px 11px; border-radius: 13px;
    border: 1px solid var(--dm-border); background: linear-gradient(135deg, color-mix(in srgb, var(--blue) 10%, var(--input)), var(--input));
    > small { color: var(--secondary); font-size: 10px; }
  }
  .district-value {
    display: flex; align-items: baseline; flex-wrap: wrap; gap: 5px; margin: 0; color: var(--text); font-size: clamp(21px, 2vw, 27px); font-weight: 760; line-height: 1.2; font-variant-numeric: tabular-nums; letter-spacing: -.02em;
    em { color: var(--secondary); font-size: 10px; font-weight: 500; font-style: normal; letter-spacing: 0; }
    &.missing { color: var(--secondary); font-size: 17px; font-weight: 650; }
  }
  .value-reason { color: var(--secondary); font-size: 10px; line-height: 1.4; }
  .detail-rank {
    display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 7px 9px; border-radius: 10px; background: color-mix(in srgb, var(--text) 3%, transparent);
    span { color: var(--secondary); font-size: 10px; }
    b { color: var(--blue); font-size: 14px; font-variant-numeric: tabular-nums; small { color: var(--secondary); font-size: 10px; font-weight: 500; } }
  }
  .detail-alias { display: flex; align-items: flex-start; gap: 4px; line-height: 1.5; svg { flex: none; margin-top: 2px; color: var(--blue); } }
  .detail-section-title { display: flex; align-items: center; justify-content: space-between; gap: 6px; margin-top: 2px; span { color: var(--secondary); font-size: 9px; } }
  .district-history { height: 195px; }
  .detail-no-history { display: flex; align-items: center; gap: 7px; padding: 11px; border-radius: 10px; border: 1px dashed var(--dm-border); color: var(--secondary); font-size: 11px; line-height: 1.5; svg { flex: none; opacity: .7; } }
  .district-source { margin: 0; padding: 0 3px; color: var(--secondary); font-size: 10px; line-height: 1.7; }
  .district-results { border-top: 1px solid var(--dm-border); padding-top: 14px; display: grid; gap: 10px; }
  .results-head {
    display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 6px;
    .district-eyebrow { margin-bottom: 1px; }
    h2 { margin: 0; font-size: 16px; }
    > small { color: var(--secondary); font-size: 10px; }
  }
  .district-stats { margin: 0; div { border: 1px solid var(--dm-border); background: linear-gradient(145deg, var(--input), color-mix(in srgb, var(--blue) 4%, var(--input))); border-radius: 12px; padding: 9px 11px; transition: transform 180ms ease, border-color 180ms ease; &:hover { transform: translateY(-1px); border-color: color-mix(in srgb, var(--blue) 22%, transparent); } } dt { font-size: 10px; } dd { font-size: 16px; font-variant-numeric: tabular-nums; } }
  .result-filters { align-items: end; padding: 9px 10px; border: 1px solid var(--dm-border); border-radius: 13px; background: color-mix(in srgb, var(--input) 62%, transparent); }
  .district-search .search-field { position: relative; display: flex; align-items: center; svg { position: absolute; left: 9px; color: var(--secondary); pointer-events: none; } input { padding-left: 28px !important; min-width: 160px; font-size: 12px; } }
  .select-with-icon { position: relative; display: inline-flex; align-items: center; svg { position: absolute; left: 9px; color: var(--secondary); pointer-events: none; } select { padding-left: 27px; font-size: 12px; } }
  .district-check { display: flex !important; flex-direction: row; align-items: center; gap: 6px !important; padding: 7px 3px; cursor: pointer; user-select: none; input { accent-color: var(--blue); width: 14px; height: 14px; } }
  .result-count { margin-left: auto; color: var(--secondary); font-size: 10px; font-variant-numeric: tabular-nums; padding-bottom: 8px; }
  .district-table {
    width: 100%; border-collapse: separate; border-spacing: 0 4px; white-space: nowrap;
    th { position: sticky; top: 0; z-index: 1; background: color-mix(in srgb, var(--glass-strong) 92%, transparent); backdrop-filter: blur(8px); color: var(--secondary); font-size: 10px; font-weight: 650; padding: 8px 9px; text-align: left; border-bottom: 1px solid var(--dm-border); }
    td { padding: 8px 9px; font-size: 12px; color: var(--text); font-variant-numeric: tabular-nums; border-bottom: 1px solid color-mix(in srgb, var(--text) 5%, transparent); transition: background 160ms ease; }
    tbody tr { transition: background 160ms ease, box-shadow 160ms ease; &:hover td { background: color-mix(in srgb, var(--blue) 5%, transparent); } }
    .district-name { padding: 2px 4px; border-radius: 6px; font-weight: 650; &:hover { background: color-mix(in srgb, var(--blue) 10%, transparent); } }
    .district-selected td { background: color-mix(in srgb, var(--blue) 10%, transparent); }
    .district-selected td:first-child { border-radius: 9px 0 0 9px; box-shadow: inset 2px 0 0 var(--blue); }
    .district-selected td:last-child { border-radius: 0 9px 9px 0; }
    .district-row-missing td { color: var(--secondary); }
  }
  .cell-missing { display: inline-flex; align-items: center; padding: 1px 6px; border-radius: 5px; background: color-mix(in srgb, var(--secondary) 9%, transparent); color: var(--secondary); font-size: 10px; }
  .cell-unit { color: var(--secondary); font-size: 9px; font-weight: 400; }
  .cell-up { color: #14806a !important; font-weight: 650; }
  .cell-down { color: #c05858 !important; font-weight: 650; }
  .source-link { font-size: 11px; &:hover { text-decoration: underline; } }
  .table-empty { text-align: center; padding: 22px !important; color: var(--secondary) !important; }
  .district-scale { margin: 6px 0; line-height: 1.6; font-variant-numeric: tabular-nums; }

  /* Loading skeleton */
  .district-skeleton { display: grid; gap: 13px; }
  .dm-skeleton {
    position: relative; overflow: hidden; border-radius: 17px; border: 1px solid var(--dm-border);
    background: color-mix(in srgb, var(--input) 72%, transparent);
    &::after { content: ""; position: absolute; inset: 0; pointer-events: none; transform: translateX(-100%); background: linear-gradient(100deg, transparent 25%, color-mix(in srgb, var(--blue) 9%, var(--glass-strong)) 50%, transparent 75%); animation: dm-shimmer 1.5s ease-in-out infinite; }
  }
  .skeleton-timeline { height: 78px; }
  .district-skeleton .district-layout { align-items: stretch; }
  .skeleton-side, .skeleton-detail { display: grid; align-content: start; gap: 9px; padding: 16px; min-height: 338px; }
  .skeleton-side i, .skeleton-detail i { display: block; height: 40px; border-radius: 10px; background: color-mix(in srgb, var(--text) 6%, transparent); &:nth-child(2) { width: 82%; } &:nth-child(3) { width: 66%; } &:nth-child(1) { height: 12px; width: 42%; } }
  .skeleton-map { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px; min-height: 360px; color: var(--secondary); font-size: 11px; background: radial-gradient(circle at 50% 46%, color-mix(in srgb, var(--blue) 12%, var(--input)), color-mix(in srgb, var(--input) 75%, transparent) 68%); small { display: inline-flex; align-items: center; gap: 5px; position: relative; z-index: 1; } }
  .skeleton-ring { width: 128px; height: 128px; border-radius: 50%; border: 1px dashed color-mix(in srgb, var(--blue) 34%, transparent); position: absolute; animation: dm-breathe 2.1s ease-in-out infinite; &.delay { width: 218px; height: 218px; animation-delay: .4s; opacity: .6; } }
}

/* Motion */
.district-view { animation: dm-view-in 420ms cubic-bezier(.2,.8,.2,1) both; }
.district-empty { animation: dm-empty-in 340ms cubic-bezier(.2,.8,.2,1) both; }
.year-flip-enter-active, .year-flip-leave-active { transition: opacity 150ms ease, transform 180ms cubic-bezier(.2,.8,.2,1); }
.year-flip-enter-from { opacity: 0; transform: translateY(7px) scale(.94); }
.year-flip-leave-to { opacity: 0; transform: translateY(-6px) scale(.96); }
.value-pop-enter-active, .value-pop-leave-active { transition: opacity 170ms ease, transform 220ms cubic-bezier(.2,.82,.2,1); }
.value-pop-enter-from { opacity: 0; transform: translateY(7px) scale(.985); }
.value-pop-leave-to { opacity: 0; transform: translateY(-4px) scale(.99); }
.hint-slide-enter-active, .hint-slide-leave-active { transition: opacity 200ms ease, transform 230ms cubic-bezier(.2,.8,.2,1); }
.hint-slide-enter-from, .hint-slide-leave-to { opacity: 0; transform: translateY(-4px); }
.empty-fade-enter-active, .empty-fade-leave-active { transition: opacity 220ms ease, transform 240ms cubic-bezier(.2,.8,.2,1); }
.empty-fade-enter-from, .empty-fade-leave-to { opacity: 0; transform: scale(.985); }
@keyframes dm-view-in { from { opacity: 0; transform: translateY(7px); } to { opacity: 1; transform: none; } }
@keyframes dm-empty-in { from { opacity: 0; transform: translateY(6px) scale(.985); } to { opacity: 1; transform: none; } }
@keyframes dm-shimmer { to { transform: translateX(100%); } }
@keyframes dm-breathe { 0%, 100% { transform: scale(.97); opacity: .45; } 50% { transform: scale(1.03); opacity: .9; } }

@media (max-width: 1160px) {
  .district-map-page {
    .district-layout { grid-template-columns: 160px minmax(0, 1fr); }
    .district-detail { grid-column: 1 / -1; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); align-items: start; gap: 8px 14px;
      .detail-head, label, .district-value-slot, .detail-rank, .detail-alias, .detail-section-title, .district-history, .detail-no-history { grid-column: auto; }
      .district-value-slot { min-height: 88px; }
    }
  }
}
@media (max-width: 760px) {
  .district-map-page {
    .district-timeline { grid-template-columns: minmax(0, 1fr) auto; }
    .timeline-track { grid-column: 1 / -1; grid-row: 2; }
    .timeline-step { justify-self: end; }
    .district-layout { grid-template-columns: minmax(0, 1fr); }
    .district-layers { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 5px; h2, p, > small, .district-reset { grid-column: 1 / -1; } > button { margin: 0; } }
    .district-detail { grid-column: auto; display: flex; }
    .district-chart-wrap { min-height: 320px; }
    .district-chart { height: 360px; }
    .district-status small { display: none; }
    .result-count { margin-left: 0; width: 100%; padding: 0; }
    .skeleton-side { display: none; }
    .district-skeleton .district-layout { grid-template-columns: minmax(0, 1fr); }
  }
}
@media (max-width: 520px) {
  .district-map-page {
    .district-panel { border-radius: 18px; padding: 10px; }
    .district-timeline { padding: 9px; gap: 9px; }
    .timeline-lead small { display: none; }
    .timeline-ticks { gap: 1px; }
    .timeline-ticks button { font-size: 8px; padding-inline: 0; }
    .district-layers { grid-template-columns: minmax(0, 1fr); }
    .district-chart-wrap { min-height: 290px; }
    .district-chart { height: 330px; }
    .district-empty { inset: 4% 2%; padding: 13px; }
  }
}
:global(:root[data-motion="off"]) .district-view,
:global(:root[data-motion="off"]) .district-empty,
:global(:root[data-motion="off"]) .dm-skeleton::after,
:global(:root[data-motion="off"]) .skeleton-ring,
:global(:root[data-motion="off"]) .tick-bar b,
:global(:root[data-motion="off"]) .layer-meter b { animation: none !important; transition: none !important; }
@media (prefers-reduced-motion: reduce) {
  .district-view, .district-empty, .dm-skeleton::after, .skeleton-ring { animation: none !important; }
  .district-map-page *, .district-map-page *::before, .district-map-page *::after { transition-duration: .01ms !important; animation-duration: .01ms !important; animation-iteration-count: 1 !important; scroll-behavior: auto !important; }
}
</style>
