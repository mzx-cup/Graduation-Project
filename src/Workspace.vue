<script setup lang="ts">
import {useTimeline} from "./composables/useTimeline";
import { computed, ref, watch, defineAsyncComponent } from "vue";
import { useRoute } from "vue-router";
import {
  ArrowUpRight,
  ArrowDownRight,
  ArrowRight,
  Download,
  Info,
  Database,
  ExternalLink,
  Search,
  Play,
  Pause,
  FileText,
  ShieldCheck,
  CheckCheck,
  Layers,
  Hexagon,
  X,
} from "lucide-vue-next";
import { useDataStore } from "./store";
import { useUiStore } from "./ui";
import ChartCard from "./components/ChartCard.vue";
import ChartView from "./components/ChartView.vue";
import KpiCard from "./components/KpiCard.vue";
import * as charts from "./charts";
import TopicCharts from "./components/TopicCharts.vue";
import {
  colors,
  fmt,
  pearson,
  downloadText,
  csvCell,
} from "./utils";
import { annualPairs, metricDefs, modes, summarizePanel } from "./domain/panel";
import WeightExperiment from "./components/WeightExperiment.vue";
import ResearchFinding from "./components/ResearchFinding.vue";
import ResearchFilters from "./components/ResearchFilters.vue";
const RecordsTable = defineAsyncComponent(() => import("./components/RecordsTable.vue"));
import MethodsContent from "./components/MethodsContent.vue";
import type { RecordRow } from "./types";
const store = useDataStore(),
  route = useRoute(),
  ui = useUiStore();
const page = computed(() => route.path.slice(1));
const content: Record<
  string,
  { title: string; en: string; description: string }
> = {
  overview: {
    title: "四市城乡收入与消费概览",
    en: "THE BIG PICTURE",
    description: "以四座城市为坐标，观察收入与消费的时间变迁。",
  },
  income: {
    title: "收入的增长，生活的底气",
    en: "INCOME LANDSCAPE",
    description: "从收入水平到来源结构，理解城乡居民的获得感。",
  },
  consumption: {
    title: "每一笔消费，都是生活的切面",
    en: "CONSUMPTION PATTERNS",
    description: "观察消费规模与支出结构，发现城乡生活方式的差异。",
  },
  gap: {
    title: "读懂差距，也看见靠近",
    en: "DISTANCE & CONVERGENCE",
    description: "相对差距与绝对差额，一起呈现城乡发展的两面。",
  },
  correlation: {
    title: "收入与消费，如何一起变化",
    en: "CONNECTED PATTERNS",
    description: "用散点与相关系数，探索收入与消费之间的关联。",
  },
  evaluation: {
    title: "用多个维度，观察共同发展",
    en: "A MULTIDIMENSIONAL VIEW",
    description: "在统一的指标与权重下，探索四市城乡收支的发展特征。",
  },
  data: {
    title: "每一个数字，都有来处",
    en: "BEHIND THE NUMBERS",
    description: "查看已发布的收支数据、官方来源与核验记录。",
  },
  methods: {
    title: "让分析，有迹可循",
    en: "RESEARCH NOTES",
    description: "从统计口径到计算公式，理解数据背后的研究方法。",
  },
};
const heading = computed(() => content[page.value] ?? content.overview!);
const structureYear = ref(2024);
const structureYears = computed(() => store.dataset?.meta.structureYears ?? [2024]);
const panel = computed(() => summarizePanel(store.rows, store.selected, store.years, store.sampleMode));
const kpis = computed(() => panel.value.kpis);
const sampleLabel = computed(() => panel.value.sampleLabel + (panel.value.sampleLabel.includes("、") ? " · 简单均值" : ""));
const ratioKind = ref<"incomeRatio" | "consumptionRatio">("incomeRatio"),
  barKind = ref<"income" | "consumption">("income");
const group = ref("城镇"),
  structureGroup = ref("城镇"),
  differenced = ref(false),
  showNote = ref(true);
const incomeChart = computed(() =>
  charts.trend(
    store.rows,
    store.selected,
    store.years,
    "income",
    store.dark,
    store.benchmark ? (store.dataset?.national ?? []) : [],
  ),
);
const consumptionChart = computed(() =>
  charts.trend(
    store.rows,
    store.selected,
    store.years,
    "consumption",
    store.dark,
    store.benchmark ? (store.dataset?.national ?? []) : [],
  ),
);
const ratioChart = computed(() =>
  charts.ratioBars(store.latest, ratioKind.value, store.dark),
);
const comparisonChart = computed(() =>
  charts.comparison(store.latest, barKind.value, store.dark),
);
const heatChart = computed(() =>
  charts.heatmap(
    store.rows,
    store.selected,
    store.years,
    store.dark,
    ratioKind.value,
  ),
);
const incomeRatioChart = computed(() =>
  charts.metricTrend(
    store.rows,
    store.selected,
    store.years,
    "incomeRatio",
    store.dark,
  ),
);
const consumptionRatioChart = computed(() =>
  charts.metricTrend(
    store.rows,
    store.selected,
    store.years,
    "consumptionRatio",
    store.dark,
  ),
);
const incomeGapChart = computed(() =>
  charts.metricTrend(
    store.rows,
    store.selected,
    store.years,
    "incomeGap",
    store.dark,
  ),
);
const consumptionGapChart = computed(() =>
  charts.metricTrend(
    store.rows,
    store.selected,
    store.years,
    "consumptionGap",
    store.dark,
  ),
);
const incomeGrowthChart = computed(() =>
  charts.growth(
    store.dataset?.records ?? [],
    store.selected,
    store.years,
    "income",
    store.dark,
  ),
);
const consumptionGrowthChart = computed(() =>
  charts.growth(
    store.dataset?.records ?? [],
    store.selected,
    store.years,
    "consumption",
    store.dark,
  ),
);
const urbanRateChart = computed(() =>
  charts.metricTrend(
    store.rows,
    store.selected,
    store.years,
    "urbanRate",
    store.dark,
    true,
  ),
);
const ruralRateChart = computed(() =>
  charts.metricTrend(
    store.rows,
    store.selected,
    store.years,
    "ruralRate",
    store.dark,
    true,
  ),
);
const engelChart = computed(() =>
  charts.engel(
    store.dataset?.records ?? [],
    store.dataset?.structure ?? [],
    store.selected,
    store.dark,
    structureYear.value,
  ),
);
const incomeStructureChart = computed(() =>
  charts.structureBars(
    store.dataset?.structure ?? [],
    store.selected,
    "income",
    structureGroup.value,
    store.dark,
    structureYear.value,
  ),
);
const consumptionStructureChart = computed(() =>
  charts.structureBars(
    store.dataset?.structure ?? [],
    store.selected,
    "consumption",
    structureGroup.value,
    store.dark,
    structureYear.value,
  ),
);
const scatterChart = computed(() =>
  charts.scatter(
    store.rows,
    store.selected,
    store.dark,
    group.value,
    differenced.value,
  ),
);
const radarChart = computed(() => charts.radar(store.latest, store.dark));
const scoreChart = computed(() =>
  charts.metricTrend(
    store.rows,
    store.selected,
    store.years,
    "score",
    store.dark,
  ),
);
const ranking = computed(() =>
  [...store.latest].sort((a, b) => b.score - a.score),
);
const correlations = computed(() =>
  store.selected.map((city) => {
    const rows = store.rows.filter((r) => r.city === city);
    const ik = group.value === "城镇" ? "urbanIncome" : "ruralIncome",
      ck = group.value === "城镇" ? "urbanConsumption" : "ruralConsumption";
    const pairs = annualPairs(rows, ik, ck, differenced.value);
    const xs = pairs.map(p => p[0]), ys = pairs.map(p => p[1]);
    return { city, r: pearson(xs, ys), n: xs.length };
  }),
);
const avgRatio = computed(() => panel.value.avgRatio);
const ratioChange = computed(() => panel.value.ratioChange);
const structureYearNote = computed(() => `${structureYear.value} 年结构截面，独立于趋势年份筛选；分项占比以分项合计为分母。缺少完整分类的城市留空，不填 0。`);
const {playing,play,seek,speed,stop,limit}=useTimeline();
function exportCsv() {
  exportRows(store.rows);
}
function exportRows(rows: RecordRow[]) {
  if (!rows.length) {
    ui.notify("当前没有可导出的匹配记录", "info");
    return;
  }
  const head = [
    "城市",
    "年份",
    ...metricDefs.map((m) => m.label + "_元"),
    "城乡收入比",
    "城乡消费比",
    "收入绝对差_元",
    "消费绝对差_元",
    "城镇消费率_%",
    "农村消费率_%",
    "熵权综合得分",
  ];
  const data = rows.map((r) => [
    r.city,
    r.year,
    ...metricDefs.map((m) => r[m.key]),
    r.incomeRatio.toFixed(6),
    r.consumptionRatio.toFixed(6),
    r.incomeGap,
    r.consumptionGap,
    r.urbanRate,
    r.ruralRate,
    r.score.toFixed(6),
  ]);
  downloadText(
    `城乡收支_${store.start}-${store.end}.csv`,
    "\uFEFF" +
      [head, ...data].map((row) => row.map(csvCell).join(",")).join("\r\n"),
    "text/csv;charset=utf-8",
  );
  ui.notify(`已生成 ${rows.length} 条记录的 CSV，已交给浏览器下载`);
}
function exportReport() {
  ui.notify("分析简报已生成，已交给浏览器下载");
  downloadText(
    `城乡收支分析_${store.start}-${store.end}.txt`,
    [
      `城乡居民收入与消费分析简报`,
      `${store.start}—${store.end} | ${store.selected.join("、")}`,
      `名义人均金额 · ${modes[store.sampleMode]} · 期末：${sampleLabel.value}。城市年度覆盖 ${panel.value.actual}/${panel.value.expected}。`,
      ``,
      ...kpis.value.map(
        (k) =>
          `${k.label}：${k.value === null ? "—（期末无符合口径的观测）" : `${fmt(k.value)} 元/人`}${
            k.growth === null
              ? ""
              : `；较 ${store.start} 年累计变化 ${k.growth.toFixed(2)}%`
          }`,
      ),
      ``,
      `${store.end} 年城乡收入比的样本简单均值：${avgRatio.value === null ? "—（期末无符合口径的观测）" : avgRatio.value.toFixed(3)}`,
      ratioChange.value === null
        ? `较期初的相对差距变化：—（${panel.value.note}）`
        : `较期初${ratioChange.value >= 0 ? "下降" : "上升"} ${Math.abs(ratioChange.value).toFixed(3)}`,
      ``,
      `${store.end} 年探索性熵权综合评价（非官方排名）：`,
      ...ranking.value.map(
        (r, i) => `${i + 1}. ${r.city}：${r.score.toFixed(3)}`,
      ),
      ``,
      `${group.value}${differenced.value ? "一阶差分" : "水平值"}相关系数（不代表因果）：`,
      ...correlations.value.map(
        (r) =>
          `${r.city}：r=${r.r?.toFixed(4) ?? "样本不足或方差为零"}，n=${r.n}`,
      ),
      ``,
      `熵权评分模型的固定定标窗口为四市2020—2025年24条观测（模型参数，不随研究期筛选改变），指标权重：`,
      ...Object.entries(store.dataset!.meta.weights).map(
        ([k, v]) => `${k}: ${(v * 100).toFixed(4)}%`,
      ),
      ``,
      `数据来源：`,
      ...store.dataset!.sources.map(
        (s) => `${s.id}. ${s.title} ${s.table}\n${s.url}`,
      ),
      ``,
      `核验说明：官方年鉴图片人工逐项读取，可能仍有人工误差。详见本项目核验日志；原始文件保留。`,
      `单城年度样本较少；共同时间趋势、疫情冲击及名义价格变化可能影响分析。`,
    ].join("\n"),
  );
}
// Data table uses the same filters as the charts, then applies local search and sorting.
const dataTab = ref("records");
watch(() => route.path === "/data" ? route.query.tab : undefined, (tab) => {
  if (tab === "sources") dataTab.value = "sources";
  else if (tab === "records") dataTab.value = "records";
}, {immediate: true});
watch(() => store.chartPlan, plan => { if (plan) dataTab.value = "records"; });
const sourceQuery = ref("");
const filteredSources = computed(() =>
  store.dataset!.sources.filter((s) =>
    `${s.title} ${s.indicator} ${s.coverage}`.includes(
      sourceQuery.value.trim(),
    ),
  ),
);
const substantiveCorrections = computed(() =>
  store.dataset!.corrections.filter(
    (r) => r.年份 < 2018 || Math.abs(r.原文件值 - r.核验值) > 0.51,
  ),
);
const downloads = [
  {
    name: "第一版归档：核验后的四市收支",
    file: "verified_core.csv",
    detail: "52 条城市年度记录",
  },
  {
    name: "第一版归档：全国参照数据",
    file: "national_benchmark.csv",
    detail: "2013—2024 年 · 12 条",
  },
  {
    name: "第一版归档：城乡差距与综合得分",
    file: "derived_indicators.csv",
    detail: "重新计算 · 52 条",
  },
  {
    name: "2024 年城乡结构",
    file: "verified_structure_2024.csv",
    detail: "收入与消费 · 96 个分项",
  },
  {
    name: "逐项核验日志",
    file: "verification_log.csv",
    detail: "304 个数值的比对记录",
  },
  {
    name: "官方来源索引",
    file: "sources.csv",
    detail: "链接、原件位置与 SHA256",
  },
  {
    name: "第一版归档：熵权指标权重",
    file: "entropy_weights.csv",
    detail: "6 项指标 · 固定定标",
  },
  {
    name: "第一版归档：收入消费相关系数",
    file: "correlation.csv",
    detail: "水平值与一阶差分 · 8 条",
  },
  {
    name: "独立来源复核",
    file: "secondary_source_checks.csv",
    detail: "上海与天津的官方正文对照",
  },
  {
    name: "助手转录更正记录",
    file: "transcription_review.csv",
    detail: "3 处上一轮读图失误的恢复记录",
  },
];
const weightLabels: Record<string, string> = {
  urbanIncome: "城镇人均收入",
  ruralIncome: "农村人均收入",
  urbanConsumption: "城镇人均消费",
  ruralConsumption: "农村人均消费",
  incomeRatio: "城乡收入比",
  consumptionRatio: "城乡消费比",
};
</script>

<template>
  <main class="workspace">
    <section class="page-intro">
      <div>
        <div class="eyebrow"><span></span>{{ heading.en }}</div>
        <h1>{{ heading.title }}</h1>
        <p>{{ heading.description }}</p>
      </div>
      <div class="intro-actions">
        <RouterLink v-if="page === 'overview'" to="/brief" class="button subtle" aria-label="研究简报"><FileText :size="15" />研究简报</RouterLink><button class="button subtle report-button" @click="exportReport">
          <FileText :size="15" />导出简报</button
        ><button class="button primary" aria-label="导出数据" @click="exportCsv">
          <Download :size="15" />导出数据
        </button>
      </div>
    </section>

    <ResearchFilters v-if="page !== 'methods'" :panel="panel"
      :show-mode="['overview','gap','income','consumption'].includes(page)" @pause="stop" />

    <template v-if="page === 'overview'">
      <ResearchFinding />
      <RouterLink class="board-link" to="/dashboard">我的仪表盘 · 自定义布局、联动筛选与整页解读 <ArrowUpRight :size="15" /></RouterLink>
      <div class="section-caption">
        <span
          ><span class="tiny-dot"></span>{{ store.end }} 年 ·
          {{
            sampleLabel
          }}</span
        ><span>名义金额 · 单位：元 / 人 <Info :size="12" /></span>
      </div>
      <section class="kpi-grid">
        <KpiCard
          v-for="(k, i) in kpis"
          :key="k.key"
          v-bind="{
            label: k.label,
            value: k.value,
            growth: k.growth,
            note: panel.note,
            series: k.series,
          }"
          :index="i"
          :start="store.start"
        />
      </section>
      <div class="dashboard-grid">
        <ChartCard
          class="span-8 trend-card"
          title="城乡居民收入趋势"
          subtitle="一条曲线，一段生活的变化"
          tag="INCOME"
          ><template #actions
            ><label class="benchmark-toggle"
              ><input
                v-model="store.benchmark"
                type="checkbox"
              />全国参照</label
            ></template
          ><ChartView
            :option="incomeChart"
            label="四市城乡人均可支配收入趋势折线图" :trace="{ metric: '可支配收入', unit: '元/人' }"
          /><template #footer
            ><span class="line-key solid"></span>城镇居民
            <span class="line-key dashed"></span>农村居民<span
              class="foot-right"
              >{{ store.start }}—{{ store.end }} · 元 / 人</span
            ></template
          ></ChartCard
        >
        <ChartCard
          class="span-4"
          title="城乡差距，一眼看见"
          :subtitle="`${store.end} 年 · 城乡人均值之比`"
          ><template #actions
            ><select
              v-model="ratioKind"
              class="mini-select"
              aria-label="差距指标"
            >
              <option value="incomeRatio">收入比</option>
              <option value="consumptionRatio">消费比</option>
            </select></template
          ><ChartView
            :option="ratioChart"
            label="各城市城乡收支比柱状图"
          /><template #footer
            ><Info :size="12" /> 比值越接近 1，城乡相对差距越小</template
          ></ChartCard
        >
        <ChartCard
          class="span-4 bottom-card"
          :title="`${store.end} 年城乡收支对照`"
          subtitle="同一城市，两种生活视角"
          ><template #actions
            ><select
              v-model="barKind"
              class="mini-select"
              aria-label="收支指标"
            >
              <option value="income">收入</option>
              <option value="consumption">消费</option>
            </select></template
          ><ChartView
            :option="comparisonChart"
            label="各城市城乡收入或消费分组柱状图"
        /></ChartCard>
        <ChartCard
          class="span-5 bottom-card heat-card"
          :title="`城乡${ratioKind === 'incomeRatio' ? '收入' : '消费'}差距的时间切片`"
          subtitle="颜色越深，城乡比值越高"
          ><ChartView :option="heatChart" label="城乡收支比年度热力图"
        /></ChartCard>
        <ChartCard
          class="span-3 bottom-card"
          :title="`${store.end} 年综合观察`"
          subtitle="熵权法 · 探索性综合得分"
          ><ol class="ranking-list">
            <li v-for="(r, i) in ranking" :key="r.city">
              <span class="rank-index" :class="{ 'rank-first': i === 0 }">{{
                String(i + 1).padStart(2, "0")
              }}</span
              ><span class="rank-city">{{ r.city }}</span>
              <div class="rank-track">
                <span
                  :style="{ width: `${r.score}%`, background: colors[r.city] }"
                ></span>
              </div>
              <strong>{{ r.score.toFixed(1) }}</strong>
            </li>
          </ol>
          <RouterLink to="/evaluation" class="text-link rank-link"
            >查看评价方法 <ArrowRight :size="13" /></RouterLink
          ><template #footer>固定定标 · 非官方排名</template></ChartCard
        >
      </div>
      <div class="section-caption overview-section">
        <span><span class="tiny-dot"></span>消费趋势与消费率</span>
        <RouterLink to="/consumption" class="text-link">查看消费分析 <ArrowRight :size="13" /></RouterLink>
      </div>
      <div class="dashboard-grid">
        <ChartCard class="span-6" title="城乡居民消费趋势" subtitle="所选城市与年份 · 元 / 人">
          <ChartView :option="consumptionChart" label="城乡居民人均消费支出趋势" :trace="{ metric: '消费支出', unit: '元/人' }" />
        </ChartCard>
        <ChartCard class="span-6" title="农村消费支出同比" subtitle="按城市分别计算 · %">
          <ChartView :option="consumptionGrowthChart" label="农村人均消费支出同比" unit="%" />
        </ChartCard>
        <ChartCard class="span-6" title="城镇居民消费率" subtitle="消费支出占可支配收入的比例">
          <ChartView :option="urbanRateChart" label="城镇居民消费率走势" unit="%" />
        </ChartCard>
        <ChartCard class="span-6" title="农村居民消费率" subtitle="消费支出占可支配收入的比例">
          <ChartView :option="ruralRateChart" label="农村居民消费率走势" unit="%" />
        </ChartCard>
      </div>
      <div class="section-caption overview-section">
        <span><span class="tiny-dot"></span>区县与预测</span>
      </div>
      <div class="overview-links">
        <RouterLink class="glass overview-link" to="/district-map"><span><strong>区县地图</strong><small>按城市、年份和指标查看已发布区县数据</small></span><ArrowRight :size="18" /></RouterLink>
        <RouterLink class="glass overview-link" to="/pipeline?tab=forecast"><span><strong>2026 年预测</strong><small>查看历史走势、外推值和本地 AI 解读</small></span><ArrowRight :size="18" /></RouterLink>
      </div>
      <div class="timeline">
        <button
          class="icon-button play-button"
          :aria-label="playing ? '暂停年份播放' : '播放年份变化'"
          :disabled="store.start>=limit" @click="play"
        >
          <Pause v-if="playing" :size="14" /><Play v-else :size="14" /></button
        ><span>时间漫游</span
        ><span class="timeline-year">{{ store.start }}</span
        ><input
          aria-label="时间漫游结束年份"
          type="range"
          :min="store.start"
          :max="limit" @pointerdown="stop"
          :value="store.end"
          @input="seek(Number(($event.target as HTMLInputElement).value))"
        /><span class="timeline-year">{{limit}}</span
        ><strong>{{ store.end }}</strong>
          <select aria-label="播放速度" v-model.number="speed">
            <option v-for="s in [0.5,1,1.5,2]" :key="s" :value="s">{{s}}×</option>
          </select>
      </div>
    </template>

    <template v-else-if="page === 'income' || page === 'consumption'">
      <div class="section-caption">
        <span
          >{{ store.end }} 年 ·
          {{
            sampleLabel
          }}</span
        ><span>金额为名义人均值</span>
      </div>
      <section class="kpi-grid two-metrics">
        <KpiCard
          v-for="(k, i) in kpis.filter((k) =>
            page === 'income'
              ? k.key.includes('Income')
              : k.key.includes('Consumption'),
          )"
          :key="k.key"
          v-bind="{
            label: k.label,
            value: k.value,
            growth: k.growth,
            note: panel.note,
            series: k.series,
          }"
          :index="page === 'income' ? i : i + 2"
          :start="store.start"
        />
        <article class="glass summary-note">
          <span class="eyebrow">OBSERVATION</span>
          <h3>
            {{
              page === "income"
                ? "把增长和均衡放在一起看"
                : "消费规模之外，还有消费结构"
            }}
          </h3>
          <p>
            {{
              page === "income"
                ? avgRatio === null
                  ? `${store.end} 年所选城市缺少观测，暂无法给出城乡收入比。`
                  : `${sampleLabel} · ${store.end} 年城乡收入比简单均值为 ${avgRatio.toFixed(2)}。收入比下降，表示相对差距收窄，不一定意味着绝对差额下降。`
                : "消费率反映消费支出与可支配收入的关系；结构图帮助比较支出方向，不能直接据此推断生活质量。"
            }}
          </p>
        </article>
      </section>
      <div class="dashboard-grid analysis-grid">
        <ChartCard
          class="span-8"
          :title="page === 'income' ? '城乡居民收入趋势' : '城乡居民消费趋势'"
          subtitle="实线为城镇，虚线为农村 · 元 / 人"
          ><template #actions
            ><label class="benchmark-toggle"
              ><input
                v-model="store.benchmark"
                type="checkbox"
              />全国参照</label
            ></template
          ><ChartView
            :option="page === 'income' ? incomeChart : consumptionChart"
            label="城乡人均收支年度趋势" :trace="{ metric: page === 'income' ? '可支配收入' : '消费支出', unit: '元/人' }" /></ChartCard
        ><ChartCard
          class="span-4"
          title="农村居民年度增长率"
          subtitle="同比名义增长 · %"
          ><ChartView
            :option="
              page === 'income' ? incomeGrowthChart : consumptionGrowthChart
            "
            label="农村人均收支同比增长率"
          /><template #footer>同比按相邻年度原值计算</template></ChartCard
        ><ChartCard
          class="span-7"
          :title="page === 'income' ? '收入从哪里来' : '消费花在哪里'"
          :subtitle="`${structureYear} 年 · 同口径结构对比`"
          ><template #actions
            ><div class="structure-actions"><select v-model.number="structureYear" class="mini-select" aria-label="结构分析年份"><option v-for="y in structureYears" :key="y" :value="y">{{y}} 年</option></select><div v-travel class="segmented small">
              <button
                v-for="g in ['城镇', '农村']"
                :key="g"
                :class="{ active: structureGroup === g }"
                @click="structureGroup = g"
              >
                {{ g }}
              </button>
            </div></div></template
          ><ChartView
            :option="
              page === 'income'
                ? incomeStructureChart
                : consumptionStructureChart
            "
            :label="`${structureYear}年${structureGroup}居民${page==='income'?'收入':'消费支出'}结构占比堆叠图`" :context="`${structureYear} 年 · ${store.selected.join('、')} · ${structureGroup}`" unit="%"
          /><template #footer>{{ structureYearNote }}</template></ChartCard
        ><ChartCard
          class="span-5"
          :title="page === 'income' ? '城乡收入比的变化' : '城乡消费比的变化'"
          subtitle="比值越接近 1，相对差距越小"
          ><ChartView
            :option="
              page === 'income' ? incomeRatioChart : consumptionRatioChart
            "
            label="城乡收入或消费比趋势"
        /></ChartCard>
      </div>
      <div v-if="page === 'consumption'" class="dashboard-grid analysis-grid">
        <ChartCard
          class="span-6"
          title="城镇居民消费率"
          subtitle="人均消费支出 / 人均可支配收入 · %"
          ><ChartView
            :option="urbanRateChart"
            label="城镇居民消费率年度趋势" /></ChartCard
        ><ChartCard
          class="span-6"
          title="农村居民消费率"
          subtitle="人均消费支出 / 人均可支配收入 · %"
          ><ChartView :option="ruralRateChart" label="农村居民消费率年度趋势"
        /></ChartCard>
        <ChartCard
          class="span-12"
          :title="`${structureYear} 年城乡恩格尔系数`"
          subtitle="所选结构截面 · 食品烟酒支出 / 人均消费支出 × 100%"
          ><ChartView
            :option="engelChart"
            :label="`${structureYear}年城乡恩格尔系数对比`" :context="`${structureYear} 年 · ${store.selected.join('、')}`" unit="%"
          /><template #footer
            ><Info :size="12" />按上方结构年份显示，缺失保持空白；系数描述食品烟酒支出占比，不单独判断生活质量。</template
          ></ChartCard
        >
      </div>
    </template>

    <template v-else-if="page === 'gap'">
      <section class="stat-strip glass">
        <div>
          <small>{{ store.end }} 年城乡收入比简单均值</small
          ><strong v-if="avgRatio !== null"
            >{{ avgRatio.toFixed(3) }}<em>倍</em></strong
          ><strong v-else>—</strong>
        </div>
        <div>
          <small>较 {{ store.start }} 年的相对差距变化</small
          ><strong
            v-if="ratioChange !== null"
            :class="ratioChange >= 0 ? 'positive' : 'negative'"
            ><component
              :is="ratioChange >= 0 ? ArrowDownRight : ArrowUpRight"
              :size="25"
            />{{ Math.abs(ratioChange).toFixed(3) }}<em>倍</em></strong
          ><strong v-else
            >—<em
              >{{ panel.note }}</em
            ></strong
          >
        </div>
        <div class="strip-note">
          <Info :size="20" />
          <p>
            相对差距收窄，与绝对差额扩大可能同时发生。<br />请结合两类指标进行判断。
          </p>
        </div>
      </section>
      <div class="dashboard-grid analysis-grid">
        <ChartCard
          class="span-6"
          title="相对收入差距"
          subtitle="城乡人均可支配收入比"
          ><ChartView
            :option="incomeRatioChart"
            label="城乡收入比趋势" /></ChartCard
        ><ChartCard
          class="span-6"
          title="相对消费差距"
          subtitle="城乡人均消费支出比"
          ><ChartView
            :option="consumptionRatioChart"
            label="城乡消费比趋势" /></ChartCard
        ><ChartCard
          class="span-6"
          title="绝对收入差额"
          subtitle="城镇人均收入 − 农村人均收入 · 元"
          ><ChartView
            :option="incomeGapChart"
            label="城乡收入绝对差趋势" /></ChartCard
        ><ChartCard
          class="span-6"
          title="绝对消费差额"
          subtitle="城镇人均消费 − 农村人均消费 · 元"
          ><ChartView
            :option="consumptionGapChart"
            label="城乡消费绝对差趋势" /></ChartCard
        ><ChartCard
          class="span-12"
          title="差距的时间地图"
          subtitle="横向观察同城变化，纵向比较城市差异"
          ><template #actions
            ><select
              v-model="ratioKind"
              class="mini-select"
              aria-label="热力图指标"
            >
              <option value="incomeRatio">收入比</option>
              <option value="consumptionRatio">消费比</option>
            </select></template
          ><ChartView :option="heatChart" label="城乡收支差距热力图"
        /></ChartCard>
      </div>
    </template>

    <template v-else-if="page === 'correlation'">
      <section v-if="showNote" class="notice glass">
        <Info :size="18" />
        <p>
          <strong>相关，不等于因果。</strong>
          收入与消费都可能随时间增长。切换“一阶差分”可以观察年度增量的关系；短年度序列仍不足以证明因果。
        </p>
        <button
          class="icon-button"
          aria-label="收起相关性提示"
          @click="showNote = false"
        >
          <X :size="15" />
        </button>
      </section>
      <div class="analysis-toolbar">
        <div v-travel class="segmented">
          <button
            v-for="g in ['城镇', '农村']"
            :key="g"
            :class="{ active: group === g }"
            @click="group = g"
          >
            {{ g }}居民
          </button>
        </div>
        <div v-travel class="segmented">
          <button
            :class="{ active: !differenced }"
            @click="differenced = false"
          >
            水平值</button
          ><button :class="{ active: differenced }" @click="differenced = true">
            一阶差分
          </button>
        </div>
      </div>
      <div class="dashboard-grid analysis-grid">
        <ChartCard
          class="span-8 tall-card"
          :title="`${group}收入与消费${differenced ? '增量' : ''}的关系`"
          subtitle="每个点代表一个城市年度观测，悬停查看数值"
          ><ChartView
            :option="scatterChart"
            label="人均收入与消费散点图" /></ChartCard
        ><ChartCard
          class="span-4 tall-card"
          title="Pearson 相关系数"
          :subtitle="`${store.start}—${store.end} · ${group}居民${differenced ? ' · 一阶差分' : ''}`"
          ><div class="correlation-list">
            <div
              v-for="r in correlations"
              :key="r.city"
              class="correlation-item"
            >
              <div>
                <span
                  class="city-dot"
                  :style="{ background: colors[r.city] }"
                ></span
                ><strong>{{ r.city }}</strong
                ><span>n = {{ r.n }}</span
                ><b :style="{ color: colors[r.city] }">{{
                  r.r?.toFixed(3) ?? "—"
                }}</b>
              </div>
              <div class="correlation-track">
                <span
                  :style="{
                    width: `${Math.abs(r.r ?? 0) * 100}%`,
                    background: colors[r.city],
                  }"
                ></span>
              </div>
            </div>
          </div>
          <p class="muted small-print">
            r ∈ [−1, 1]。至少需要 3
            个有效观测，方差为零时不计算。差分后的观测数减少 1。
          </p>
          <template #footer>描述性分析 · 不推断因果</template></ChartCard
        >
      </div>
    </template>

    <template v-else-if="page === 'evaluation'">
      <WeightExperiment :labels="weightLabels" />
      <section class="notice glass">
        <Hexagon :size="19" />
        <p>
          <strong>这是一项探索性评价。</strong> 六项指标的熵权模型固定在四市 2020—2025 年的 24
          条观测上定标与赋权（模型参数，不随研究期筛选改变）。分数用于本项目比较，属于研究模型结果。
        </p>
      </section>
      <div class="dashboard-grid analysis-grid">
        <ChartCard
          class="span-7 tall-card"
          title="六个维度，一张发展画像"
          :subtitle="`${store.end} 年 · 各指标标准化为 0—100，越向外表示该维度越高`"
          ><ChartView
            :option="radarChart"
            label="城乡收支六维标准化雷达图" /></ChartCard
        ><ChartCard
          class="span-5 tall-card"
          :title="`${store.end} 年综合评价`"
          subtitle="熵权法 · 得分范围 0—100"
          ><ol class="ranking-list ranking-large">
            <li v-for="(r, i) in ranking" :key="r.city">
              <span class="rank-index" :class="{ 'rank-first': i === 0 }">{{
                String(i + 1).padStart(2, "0")
              }}</span
              ><span class="rank-city">{{ r.city }}</span>
              <div class="rank-track">
                <span
                  :style="{ width: `${r.score}%`, background: colors[r.city] }"
                ></span>
              </div>
              <strong>{{ r.score.toFixed(2) }}</strong>
            </li>
          </ol>
          <p class="small-print muted">
            水平指标与城乡比值存在关联，熵权法不能自动消除重复信息。评价结果应结合各项原始指标理解。
          </p></ChartCard
        ><ChartCard
          class="span-7"
          title="综合得分的年度变化"
          subtitle="统一权重下的纵向比较"
          ><ChartView
            :option="scoreChart"
            label="城乡收支综合得分年度趋势" /></ChartCard
        ><ChartCard
          class="span-5"
          title="指标与权重"
          subtitle="数据离散程度决定熵权，不代表政策重要性"
          ><div class="weights-list">
            <div v-for="(w, k) in store.dataset!.meta.weights" :key="k">
              <span
                >{{ weightLabels[k]
                }}<small>{{
                  String(k).endsWith("Ratio") ? "逆向" : "正向"
                }}</small></span
              >
              <div class="weight-track">
                <i :style="{ width: `${w * 300}%` }"></i>
              </div>
              <b>{{ (w * 100).toFixed(2) }}%</b>
            </div>
          </div>
          <template #footer
            ><RouterLink to="/methods" class="text-link"
              >查看完整公式 <ArrowRight :size="12" /></RouterLink></template
        ></ChartCard>
      </div>
    </template>

    <template v-else-if="page === 'data'">
      <details class="glass experiment">
        <summary>城市年度覆盖矩阵 · {{panel.actual}} / {{panel.expected}}</summary>
        <p>有记录表示四项年度收支均已进入汇总表。缺失的格子不补零。点击有记录的年份可聚焦，使用顶部撤销恢复。</p>
        <div class="table-scroll"><table class="data-table">
          <thead><tr><th>城市</th><th v-for="year in store.years" :key="year">{{year}}</th></tr></thead>
          <tbody><tr v-for="city in store.selected" :key="city"><td>{{city}}</td>
            <td v-for="year in store.years" :key="year">
              <button class="coverage-cell" v-if="store.rows.some(r=>r.year===year && r.city===city)"
                :aria-label="city+year+'年有记录'" @click="store.focusPoint(city,year)">有记录</button>
              <span v-else>缺失</span>
            </td>
          </tr></tbody>
        </table></div>
      </details>
      <div class="data-summary">
        <article class="glass">
          <Database :size="21" />
          <div>
            <strong>{{store.dataset!.records.length}} <small>条</small></strong
            ><span>全部城市年度观测</span>
          </div>
        </article>
        <article class="glass">
          <ShieldCheck :size="21" />
          <div>
            <strong
              >{{ store.dataset!.meta.verifiedCells }} <small>项</small></strong
            ><span>原表比对（含历史档案）</span>
          </div>
        </article>
        <article class="glass">
          <Layers :size="21" />
          <div>
            <strong>48 <small>项</small></strong
            ><span>新增全国参照数值</span>
          </div>
        </article>
        <article class="glass">
          <CheckCheck :size="21" />
          <div>
            <strong
              >{{ substantiveCorrections.length }} <small>处</small></strong
            ><span>非保留精度差异</span>
          </div>
        </article>
      </div>
      <section class="glass data-panel">
        <div v-travel class="data-tabs">
          <button
            v-for="tab in [
              { id: 'records', label: '原始指标' },
              { id: 'sources', label: '官方来源' },
              { id: 'audit', label: '核验记录' },
              { id: 'downloads', label: '数据下载' },
            ]"
            :key="tab.id"
            :class="{ active: dataTab === tab.id }"
            @click="dataTab = tab.id"
          >
            {{ tab.label }}
          </button>
        </div>
        <RecordsTable v-if="dataTab === 'records'" @export="exportRows" />
        <template v-else-if="dataTab === 'sources'"
          ><div class="table-toolbar">
            <span
              >官方出版物与原表
              <small>覆盖完整核验数据集，不受顶部筛选限制</small></span
            ><label class="search-box"
              ><Search :size="15" /><input
                v-model="sourceQuery"
                placeholder="搜索来源或指标"
                aria-label="搜索官方来源"
            /></label>
          </div>
          <div class="source-list">
            <a
              v-for="s in filteredSources"
              :key="s.id"
              :href="s.url"
              target="_blank"
              rel="noopener noreferrer"
              class="source-row"
              ><span class="source-number">{{
                String(s.id).padStart(2, "0")
              }}</span>
              <div>
                <strong>{{ s.title }}</strong>
                <p>{{ s.indicator }}</p>
                <small>{{ s.table }} · 覆盖 {{ s.coverage }}</small>
              </div>
              <ExternalLink :size="16"
            /></a>
            <div v-if="!filteredSources.length" class="empty-state">
              没有匹配的来源。
            </div>
          </div></template
        >
        <template v-else-if="dataTab === 'audit'"
          ><div class="audit-intro">
            <ShieldCheck :size="27" />
            <div>
              <h3>保留原值，记录每一次复核</h3>
              <p>
                共比对 304 项数值；{{ substantiveCorrections.length }}
                处非保留精度差异，另有
                {{
                  store.dataset!.corrections.length -
                  substantiveCorrections.length
                }}
                处年鉴版本保留精度统一。已增加独立 OCR
                对照，低置信识别项另行放大核看；这仍不等同于所有值均已完成多源核验。
              </p>
            </div>
          </div>
          <div class="table-scroll">
            <table class="data-table">
              <thead>
                <tr>
                  <th>城市 / 年份</th>
                  <th>指标</th>
                  <th>原文件值</th>
                  <th>主选年鉴值</th>
                  <th>核验来源</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="a in substantiveCorrections"
                  :key="a.城市 + a.年份 + a.指标"
                >
                  <td>{{ a.城市 }} · {{ a.年份 }}</td>
                  <td>{{ a.指标 }}</td>
                  <td class="old-value">{{ fmt(a.原文件值, 1) }}</td>
                  <td class="corrected-value">{{ fmt(a.核验值, 1) }}</td>
                  <td>
                    <a
                      class="text-link"
                      :href="a.来源链接"
                      target="_blank"
                      rel="noopener noreferrer"
                      >官方原表 <ExternalLink :size="11"
                    /></a>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <section class="recheck-note">
            <strong>二次复核：纠正助手自身的转录错误</strong>
            <p>
              上一轮助手将上海 2021 年农村消费读成 27,025 元、天津 2023
              年城镇收入读成 55,335 元、重庆 2014 年农村消费读成 7,982.8
              元；现已按放大原图恢复为
              <b>27,205 元、55,355 元、7,982.6 元</b>
              并重新计算所有派生结果。用户原表这三项均正确，不属于官方来源冲突。
            </p>
            <a class="text-link" href="/data/transcription_review.csv" download
              >下载更正记录 <Download :size="12"
            /></a>
          </section>
          <div class="table-scroll">
            <table class="data-table">
              <thead>
                <tr>
                  <th>独立来源复核</th>
                  <th>年鉴值</th>
                  <th>独立发布值</th>
                  <th>结果</th>
                  <th>独立来源</th>
                </tr>
              </thead>
              <tbody>
                <tr
                  v-for="s in store.dataset!.secondaryChecks"
                  :key="s.城市 + s.年份 + s.指标"
                >
                  <td>{{ s.城市 }} · {{ s.年份 }} · {{ s.指标 }}</td>
                  <td>{{ fmt(s.主选年鉴值) }}</td>
                  <td>{{ fmt(s.独立发布值) }}</td>
                  <td>{{ s.状态 }}</td>
                  <td>
                    <a
                      class="text-link"
                      :href="s.独立发布来源"
                      target="_blank"
                      rel="noopener noreferrer"
                      >查看正文 <ExternalLink :size="11"
                    /></a>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="audit-foot">
            <p>
              原有未逐格核验的教育、医疗、耐用品、人口、CPI
              等数据保留在原始目录，本版不用于分析。
            </p>
            <a class="button subtle" href="/data/verification_log.csv" download
              ><Download :size="14" />完整核验记录</a
            >
          </div></template
        >
        <div v-else><p class="archive-notice">第二版实时数据请到 <RouterLink to="/pipeline" class="text-link">数据工程</RouterLink> 导出。以下为第一版核验档案，其历史得分不用于第二版评价。</p><div class="download-grid">
          <a
            v-for="d in downloads"
            :key="d.file"
            :href="`/data/${d.file}`"
            download
            class="download-card"
            ><span class="file-icon"><FileText :size="22" /></span>
            <div>
              <strong>{{ d.name }}</strong>
              <p>{{ d.detail }}</p>
              <small>CSV · UTF-8 BOM</small>
            </div>
            <Download :size="17"
          /></a>
        </div>
        </div>
      </section>
    </template>

    <MethodsContent v-else-if="page === 'methods'" />
    <TopicCharts v-if="['income','consumption','gap','correlation','evaluation'].includes(page)" :topic="page" />
    <footer class="workspace-footer">
      <span
        >城乡之间
        <span class="footer-dot">·</span> 四大直辖市收入与消费数据观测</span
      ><span>数据有据，分析有度 <span class="footer-dot">·</span> 2026</span>
    </footer>
  </main>
</template>
