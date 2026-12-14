<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { Grid3X3 } from "lucide-vue-next";
import { useDataStore } from "../store";
import { fmt } from "../utils";
import { measures, type Measure } from "../domain/explorer";
import { compareGrid, type MatrixMode } from "../domain/matrix";
const store = useDataStore();
const metric = defineModel<Measure>("metric", { required: true });
const mode = defineModel<MatrixMode>("mode", { required: true });
const measure = computed(() => measures.find((m) => m.key === metric.value)!);
const unit = computed(() =>
  mode.value === "delta" && measure.value.unit === "%"
    ? "百分点"
    : measure.value.unit,
);
const result = computed(() =>
  compareGrid(
    store.rows,
    store.selected,
    store.years,
    metric.value,
    mode.value,
  ),
);
const hover = ref<{ city: string; year: number; value: number | null }>();
watch(result, () => {
  hover.value = undefined;
});
function display(v: number) {
  const n = Number(v.toFixed(measure.value.unit === "倍" ? 3 : 2));
  return (
    (mode.value === "delta" && n > 0 ? "+" : "") +
    fmt(n, Number.isInteger(n) ? 0 : measure.value.unit === "倍" ? 3 : 2)
  );
}
function paint(v: number | null) {
  if (v === null) return {};
  const level = result.value.shade(v);
  const intensity = Math.round(Math.abs(level) * 85 + 10);
  return {
    backgroundColor:
      "color-mix(in srgb," +
      (level < 0 ? "#bc4d2c" : "#245abb") +
      " " +
      intensity +
      "%,var(--surface))",
    color:
      store.dark || intensity >= (level < 0 ? 82 : 78) ? "#fff" : "#071625",
  };
}
</script>
<template>
  <section class="glass experiment comparison" aria-label="城市年度热力矩阵">
    <header>
      <div>
        <h3><Grid3X3 :size="18" />城市年度热力矩阵</h3>
        <p>{{ measure.label }} · {{ unit }} · 点击数值聚焦城市和年份</p>
      </div>
      <div class="tools">
        <select v-model="metric" aria-label="矩阵指标">
          <option v-for="m in measures" :key="m.key" :value="m.key">
            {{ m.label }}
          </option>
        </select>
        <button :aria-pressed="mode === 'value'" @click="mode = 'value'">
          原值
        </button>
        <button :aria-pressed="mode === 'delta'" @click="mode = 'delta'">
          较上年增减
        </button>
      </div>
    </header>
    <div class="scale" v-if="result.count">
      <span>{{ display(mode === "value" ? result.min : -result.bound) }}</span>
      <i :class="{ diverging: mode === 'delta' }"></i>
      <span>{{ display(mode === "value" ? result.max : result.bound) }}</span>
      <span v-if="hover"
        >{{ hover.city }} · {{ hover.year }} 年　{{
          hover.value === null
            ? "无可比记录"
            : display(hover.value) + " " + unit
        }}</span
      >
      <span v-else>{{
        mode === "value"
          ? "颜色越深，数值越大"
          : "橙色为减少，蓝色为增加，按差值着色"
      }}</span>
    </div>
    <p v-else>当前范围内没有可比较的数值，请扩大年份范围或更换指标。</p>
    <div class="table-scroll" @mouseleave="hover = undefined">
      <table>
        <thead>
          <tr>
            <th scope="col">城市</th>
            <th
              v-for="y in store.years"
              :key="y"
              :class="{ lit: hover?.year === y }"
              scope="col"
            >
              {{ y }}
            </th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="row in result.table" :key="row.city">
            <th scope="row" :class="{ lit: hover?.city === row.city }">
              {{ row.city }}
            </th>
            <td v-for="c in row.cells" :key="c.year" @mouseenter="hover = c">
              <button
                :disabled="c.value === null"
                :aria-label="
                  c.city +
                  c.year +
                  '年' +
                  (c.value === null ? '无值' : display(c.value) + unit)
                "
                :style="paint(c.value)"
                @focus="hover = c"
                @blur="hover = undefined"
                @click="store.focusPoint(c.city, c.year)"
              >
                {{ c.value === null ? "—" : display(c.value) }}
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <p>
      — 表示缺少观测{{
        mode === "delta" ? "或所选范围内缺少相邻上年记录" : ""
      }}。颜色仅在当前矩阵内比较。
    </p>
  </section>
</template>
<style scoped lang="scss">
.comparison {
  margin: 18px 0;
  padding: 20px;
  border-radius: 18px;
  min-width: 0;
}
header,
.tools,
.scale,
h3 {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
header {
  justify-content: space-between;
  gap: 14px;
}
h3 {
  font-size: 16px;
  color: var(--text);
}
h3 svg,
.lit {
  color: var(--blue);
}
p,
.scale,
th {
  font-size: 12px;
  color: var(--ink-muted);
  line-height: 1.6;
}
p {
  margin-top: 6px;
}
.scale {
  margin: 12px 0;
  font-variant-numeric: tabular-nums;
}
.scale i {
  width: 110px;
  height: 8px;
  background: linear-gradient(90deg, var(--accent-soft), #245abb);
  border-radius: 5px;
}
.scale i.diverging {
  background: linear-gradient(90deg, #bc4d2c, var(--surface), #245abb);
}
.scale span:last-child {
  margin-left: auto;
}
.tools :is(select, button) {
  font-size: 13px;
  color: var(--ink-muted);
  border-radius: 9px;
  border: 1px solid var(--edge);
  background: var(--surface);
  padding: 8px 10px;
}
.tools [aria-pressed="true"] {
  background: var(--accent-soft);
  color: var(--blue);
  border-color: var(--blue);
}
table {
  width: 100%;
  border-spacing: 4px;
  border-collapse: separate;
}
th {
  font-weight: 600;
  min-width: 48px;
  padding-block: 5px;
  text-align: center;
}
tr th:first-child {
  position: sticky;
  left: 0;
  background: var(--surface);
  border-radius: 7px;
  z-index: 1;
}
td button {
  font-variant-numeric: tabular-nums;
  min-width: 90px;
  width: 100%;
  padding: 14px 5px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  transition:
    background-color 0.22s,
    transform 0.16s;
}
td button:not(:disabled):hover {
  transform: translateY(-2px);
  box-shadow: 0 3px 8px #15376c30;
}
td button:disabled {
  background: var(--track);
  color: var(--secondary);
}
</style>
