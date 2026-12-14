<script setup lang="ts">
import { computed, ref, watch } from "vue";
import {
  GripVertical,
  Plus,
  Sparkles,
  Settings2,
  ArrowUp,
  ArrowDown,
  Trash2,
} from "lucide-vue-next";
import type { EChartsOption } from "echarts";
import { base } from "./charts";
import { colors, fmt } from "./utils";
import { useDataStore } from "./store";
import { useUiStore } from "./ui";
import { remember } from "./domain/board";
import RacePanel from "./components/RacePanel.vue";
import ComparisonGrid from "./components/ComparisonGrid.vue";
import type { Measure } from "./domain/explorer";
import PriceScenario from "./components/PriceScenario.vue";
import NamedViews from "./components/NamedViews.vue";
import ChartCard from "./components/ChartCard.vue";
import ChartView from "./components/ChartView.vue";
import ResearchFilters from "./components/ResearchFilters.vue";
import { summarizePanel } from "./domain/panel";
import { measures } from "./domain/explorer";
import {
  kinds,
  initialCards,
  sizeCard,
  boardSeries,
  boardEvidence,
  move,
  validCards,
  type Card,
} from "./domain/board";
const store = useDataStore(),
  ui = useUiStore();
const key = "urban-rural:board:v1";
function readCards() {
  try {
    const stored = JSON.parse(localStorage.getItem(key) ?? "null");
    if (validCards(stored)) return stored;
  } catch {
    /* Layout preferences are optional. */
  }
  return initialCards();
}
const cards = ref<Card[]>(readCards()),
  edit = ref(false),
  dragged = ref(-1);
const history = ref({ frames: [JSON.stringify(cards.value)], cursor: 0 });
function stepLayout(direction: number) {
  const cursor = history.value.cursor + direction;
  const frame = history.value.frames[cursor];
  if (!frame) return;
  history.value.cursor = cursor;
  cards.value = JSON.parse(frame);
}
const raceMetric = ref<Measure>("ruralRate");
const matrixMetric = ref<Measure>("incomeRatio"),
  matrixMode = ref<"value" | "delta">("value");
const target = ref(-1);
const synced = ref(true),
  cursor = ref<number>();
watch([synced, edit, () => store.start, () => store.end], () => {
  cursor.value = undefined;
});
const spanOf = (c: Card) => c.span ?? (c.wide ? 12 : 6);
const preview = ref<Card>();
let gesture:
  { id: number; card: Card; x: number; y: number; step: number } | undefined;
function startResize(e: PointerEvent, card: Card) {
  const knob = e.currentTarget as HTMLElement;
  const grid = knob.closest<HTMLElement>(".board-grid");
  if (!grid || gesture) return;
  knob.setPointerCapture(e.pointerId);
  gesture = {
    id: e.pointerId,
    card,
    x: e.clientX,
    y: e.clientY,
    step:
      (grid.clientWidth + parseFloat(getComputedStyle(grid).columnGap)) / 12,
  };
}
function resize(e: PointerEvent) {
  if (!gesture || gesture.id !== e.pointerId) return;
  const { card, x, y, step } = gesture;
  preview.value = sizeCard(
    card,
    spanOf(card) + (e.clientX - x) / step,
    (card.height ?? 376) + e.clientY - y,
  );
}
function finishResize(e: PointerEvent) {
  if (!gesture || gesture.id !== e.pointerId) return;
  if (preview.value && e.type === "pointerup") {
    const index = cards.value.findIndex((c) => c.id === preview.value!.id);
    if (index >= 0) cards.value[index] = preview.value;
  }
  gesture = undefined;
  preview.value = undefined;
}
function tileStyle(card: Card) {
  const c = preview.value?.id === card.id ? preview.value : card;
  return { "--span": spanOf(c), "--plot-height": (c.height ?? 376) + "px" };
}

const link = ref<"city" | "point" | "details">("city");
const panel = computed(() =>
  summarizePanel(store.rows, store.selected, store.years, store.sampleMode),
);
watch(
  cards,
  (value) => {
    try {
      const frame = JSON.stringify(value);
      history.value = remember(history.value, frame);
      localStorage.setItem(key, frame);
    } catch {
      ui.notify("布局仅在本次访问有效", "info");
    }
  },
  { deep: true },
);
const cryptoId = () => crypto.randomUUID();
function add() {
  const next =
    measures.find((m) => !cards.value.some((c) => c.metric === m.key)) ??
    measures[0];
  cards.value.push({
    id: crypto.randomUUID(),
    metric: next.key,
    kind: "line",
    wide: false,
  });
}
function reorder(from: number, to: number) {
  cards.value = move(cards.value, from, to);
  dragged.value = -1;
  target.value = -1;
}
const panels = computed(() =>
  cards.value.map((card) => {
    const m = measures.find((x) => x.key === card.metric)!;
    const { axis, data } = boardSeries(
      card,
      store.rows,
      store.selected,
      store.years,
    );
    const rank = card.kind === "rank",
      bar = card.kind === "bar";
    const theme = base(store.dark);
    const option: EChartsOption = {
      ...theme,
      tooltip: {
        ...(theme.tooltip as object),
        trigger: "axis",
        valueFormatter: (value) =>
          typeof value === "number"
            ? fmt(value, rank ? 0 : m.unit === "倍" ? 3 : 2) +
              (rank ? " 名" : " " + m.unit)
            : "—",
      },
      legend: {
        type: "scroll",
        top: 0,
        textStyle: { color: store.dark ? "#dfeafe" : "#475a75" },
      },
      xAxis: {
        ...(theme.xAxis as object),
        type: "category",
        data: axis,
        boundaryGap: bar || axis.length === 1,
      },
      yAxis: rank
        ? {
            ...(theme.yAxis as object),
            type: "value",
            min: 1,
            max: Math.max(2, store.selected.length),
            interval: 1,
            inverse: true,
          }
        : { ...(theme.yAxis as object), type: "value", scale: !bar },
      series: data.map((series) => ({
        ...series,
        type: bar ? ("bar" as const) : ("line" as const),
        itemStyle: { color: colors[series.name] },
        symbolSize: 7,
        emphasis: { focus: "series" },
        barCategoryGap: "30%",
        barMaxWidth: 38,
        connectNulls: false,
      })),
    };
    return {
      card,
      option,
      axis,
      title: m.label,
      unit: rank ? "名次" : m.unit,
      hasData: data.some((s) => s.data.some((v) => v !== null)),
    };
  }),
);
function focus(series: number, year: number) {
  if (edit.value || link.value === "details") return;
  const city = store.selected[series];
  if (city && store.rows.some((r) => r.city === city && r.year === year))
    store.focusPoint(city, link.value === "point" ? year : undefined);
}
const metrics = computed(() =>
  measures.filter((m) => cards.value.some((c) => c.metric === m.key)),
);
function capture() {
  return {
    cards: cards.value,
    synced: synced.value,
    raceMetric: raceMetric.value,
    matrixMetric: matrixMetric.value,
    matrixMode: matrixMode.value,
    link: link.value,
    cities: store.selected,
    start: store.start,
    end: store.end,
  };
}
function restore(payload: unknown) {
  const v = payload as ReturnType<typeof capture>;
  const meta = store.dataset!.meta;
  if (
    !v ||
    !validCards(v.cards) ||
    !Array.isArray(v.cities) ||
    !v.cities.length ||
    !v.cities.every((city) => meta.cities.includes(city)) ||
    new Set(v.cities).size !== v.cities.length ||
    !Number.isInteger(v.start) ||
    !Number.isInteger(v.end) ||
    v.start < meta.startYear ||
    v.end > meta.endYear ||
    v.start > v.end
  )
    return ui.notify("此视图不适用于当前数据", "info");
  cards.value = v.cards;
  synced.value = v.synced !== false;
  raceMetric.value = measures.some((m) => m.key === v.raceMetric)
    ? v.raceMetric
    : "ruralRate";
  matrixMetric.value = measures.some((m) => m.key === v.matrixMetric)
    ? v.matrixMetric
    : "incomeRatio";
  matrixMode.value = v.matrixMode === "delta" ? "delta" : "value";
  link.value = v.link === "point" || v.link === "details" ? v.link : "city";
  store.selected = v.cities;
  store.start = v.start;
  store.end = v.end;
  store.pointFocus = null;
  ui.notify("已恢复仪表盘和筛选条件");
}
function analyze() {
  const context =
    store.selected.join("、") +
    " · " +
    store.start +
    "—" +
    store.end +
    " · " +
    store.rows.length +
    " 条城市年度观测";
  const title = "我的仪表盘 · 跨图分析";
  const evidence = JSON.stringify({
    title,
    context,
    说明: "空缺不补零。名次按数值降序，非发展水平排名。各图单位分别读取。",
    图表: boardEvidence(cards.value, store.rows, store.selected, store.years),
  });
  if (evidence.length > 8000)
    return ui.notify("图表数据过多，请减少图表或缩短时间范围", "info");
  ui.chartQuestion = {
    title,
    context,
    evidence,
    origin: {
      label: "我的仪表盘",
      url: location.href,
      version: store.dataset?.meta.datasetVersion,
    },
  };
}
</script>
<template>
  <main class="workspace board">
    <section class="page-intro">
      <div>
        <div class="eyebrow">MY DASHBOARD</div>
        <h1>我的仪表盘</h1>
        <p>同一筛选范围下比较城市、年份与指标。布局自动保存在本机浏览器。</p>
      </div>
      <div class="board-actions">
        <button
          class="button subtle"
          :aria-pressed="edit"
          @click="edit = !edit"
        >
          <Settings2 :size="16" />{{ edit ? "完成布局" : "编辑布局" }}
        </button>
        <button
          class="button primary"
          :disabled="!store.rows.length || edit"
          @click="analyze"
        >
          <Sparkles :size="16" />整页解读
        </button>
      </div>
    </section>
    <ResearchFilters :panel="panel" :show-mode="false" />
    <NamedViews
      storage="urban-rural:boards:v2"
      :version="store.dataset?.meta.datasetVersion"
      :capture="capture"
      @restore="restore"
    />
    <div class="board-tools">
      <template v-if="edit">
        <button
          class="button subtle"
          :disabled="history.cursor === 0"
          @click="stepLayout(-1)"
        >
          撤销布局
        </button>
        <button
          class="button subtle"
          :disabled="history.cursor === history.frames.length - 1"
          @click="stepLayout(1)"
        >
          重做布局
        </button>
        <button
          class="button subtle"
          :disabled="cards.length >= 10"
          @click="add"
        >
          <Plus :size="15" />添加图表
        </button>
        <button class="button subtle" @click="cards = initialCards()">
          恢复默认布局
        </button>
        <span>拖动手柄排序，右下角调整尺寸 · {{ cards.length }} / 10</span>
      </template>
      <template v-else>
        <label class="cursor-toggle"
          ><input type="checkbox" v-model="synced" /> 同步年份指针</label
        >
        <strong>点击图表</strong>
        <select class="mini-select" v-model="link" aria-label="图表联动方式">
          <option value="city">联动城市</option>
          <option value="point">联动城市与年份</option>
          <option value="details">查看详情</option>
        </select>
        <span>排名按数值从高到低，仅比较城市齐全的年份。</span>
        <RouterLink to="/data" class="text-link">查看筛选数据 →</RouterLink>
      </template>
    </div>
    <TransitionGroup tag="div" name="tile" class="board-grid">
      <div
        v-for="(p, i) in panels"
        :key="p.card.id"
        :style="tileStyle(p.card)"
        :class="[
          'board-tile',
          {
            wide: p.card.wide,
            dragging: i === dragged,
            'drop-target': dragged >= 0 && i === target && i !== dragged,
          },
        ]"
        @dragover.prevent="target = i"
        @drop.prevent="reorder(dragged, i)"
      >
        <div v-if="edit" class="board-edit">
          <button
            draggable="true"
            title="拖动卡片"
            aria-label="拖动卡片"
            @dragstart="
              dragged = i;
              $event.dataTransfer?.setData('text/plain', p.card.id);
            "
            @dragend="
              dragged = -1;
              target = -1;
            "
          >
            <GripVertical :size="17" />
          </button>
          <select v-model="p.card.metric" aria-label="卡片指标">
            <option v-for="m in measures" :key="m.key" :value="m.key">
              {{ m.label }}
            </option>
          </select>
          <select v-model="p.card.kind" aria-label="卡片图形">
            <option v-for="(name, k) in kinds" :value="k" :key="k">
              {{ name }}
            </option>
          </select>
          <select
            class="grid-width"
            aria-label="卡片宽度"
            :value="spanOf(p.card)"
            @change="
              cards[i] = sizeCard(
                p.card,
                Number(($event.target as HTMLSelectElement).value),
                p.card.height ?? 376,
              )
            "
          >
            <option v-for="n in 9" :key="n" :value="n + 3">
              {{ n + 3 === 12 ? "整行" : n + 3 === 6 ? "半宽" : n + 3 + "/12" }}
            </option>
          </select>
          <button
            :disabled="cards.length >= 10"
            @click="cards.splice(i + 1, 0, { ...p.card, id: cryptoId() })"
          >
            复制
          </button>
          <button aria-label="前移" :disabled="!i" @click="reorder(i, i - 1)">
            <ArrowUp :size="15" />
          </button>
          <button
            aria-label="后移"
            :disabled="i === cards.length - 1"
            @click="reorder(i, i + 1)"
          >
            <ArrowDown :size="15" />
          </button>
          <button
            aria-label="移除图表"
            :disabled="cards.length === 1"
            @click="cards.splice(i, 1)"
          >
            <Trash2 :size="15" />
          </button>
        </div>
        <ChartCard
          :title="p.title"
          :subtitle="
            kinds[p.card.kind] +
            ' · ' +
            p.unit +
            ' · ' +
            store.start +
            '—' +
            store.end
          "
        >
          <ChartView
            v-if="p.hasData"
            :label="p.title + ' · ' + kinds[p.card.kind]"
            :option="p.option"
            :sync-years="synced && !edit ? p.axis : undefined"
            :hover-year="cursor"
            @hover-year="cursor = $event"
            :unit="p.unit"
            :drill="link === 'details' && !edit"
            @coordinate="(s, j) => focus(s, p.axis[j])"
          />
          <p v-else class="empty-state">
            当前范围没有可展示的数据，请调整城市或年份。
          </p>
        </ChartCard>
        <button
          v-if="edit"
          class="resize-knob"
          aria-label="调整卡片尺寸"
          title="拖动或用方向键调节尺寸"
          @pointerdown.prevent="startResize($event, p.card)"
          @pointermove="resize"
          @pointerup="finishResize"
          @pointercancel="finishResize"
          @lostpointercapture="finishResize"
          @keydown.left.prevent="
            cards[i] = sizeCard(
              p.card,
              spanOf(p.card) - 1,
              p.card.height ?? 376,
            )
          "
          @keydown.right.prevent="
            cards[i] = sizeCard(
              p.card,
              spanOf(p.card) + 1,
              p.card.height ?? 376,
            )
          "
          @keydown.up.prevent="
            cards[i] = sizeCard(
              p.card,
              spanOf(p.card),
              (p.card.height ?? 376) - 24,
            )
          "
          @keydown.down.prevent="
            cards[i] = sizeCard(
              p.card,
              spanOf(p.card),
              (p.card.height ?? 376) + 24,
            )
          "
        >
          ◢
        </button>
      </div>
    </TransitionGroup>
    <RacePanel v-model="raceMetric" :editing="edit" />
    <ComparisonGrid v-model:metric="matrixMetric" v-model:mode="matrixMode" />
    <section class="glass experiment">
      <h3>联动数据 · {{ store.rows.length }} 条</h3>
      <p>下表显示原始指标值，点击城市年度可聚焦全部图表。</p>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>城市年度</th>
              <th v-for="m in metrics" :key="m.key">
                {{ m.label }} ({{ m.unit }})
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in store.rows" :key="r.city + r.year">
              <td>
                <button
                  class="text-link"
                  @click="store.focusPoint(r.city, r.year)"
                >
                  {{ r.city }} {{ r.year }}
                </button>
              </td>
              <td v-for="m in metrics" :key="m.key">
                {{ fmt(r[m.key], m.unit === "倍" ? 3 : 2) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
    <PriceScenario />
  </main>
</template>
