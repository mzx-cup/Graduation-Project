import { defineStore, storeToRefs } from "pinia";
import { computed, ref } from "vue";
import type { Dataset } from "./types";
import { useUiStore } from "./ui";
import type { ChartPlan } from "./domain/explorer";
import type { SampleMode } from "./domain/panel";
import { api } from "./api";
export const useDataStore = defineStore("data", () => {
  const dataset = ref<Dataset | null>(null);
  const loading = ref(true),
    error = ref("");
  const chartPlan = ref<ChartPlan|null>(null);
  const sampleMode = ref<SampleMode>("complete");
  const start = ref(2020),
    end = ref(2025),
    selected = ref(["重庆", "北京", "上海", "天津"]);
  const benchmark = ref(false);
  const pointFocus = ref<{ cities:string[]; start:number; end:number } | null>(null);
  const { dark } = storeToRefs(useUiStore());
  const years = computed(() =>
    Array.from(
      { length: end.value - start.value + 1 },
      (_, i) => start.value + i,
    ),
  );
  const rows = computed(() =>
    (dataset.value?.records ?? []).filter(
      (r) =>
        selected.value.includes(r.city) &&
        r.year >= start.value &&
        r.year <= end.value,
    ),
  );
  const latest = computed(() => rows.value.filter((r) => r.year === end.value));
  async function load() {
    loading.value = true;
    error.value = "";
    try {
      const initial = !dataset.value;
      dataset.value = await api<Dataset>('/api/dashboard');
      if (initial) reset();
      start.value=Math.max(dataset.value.meta.startYear,start.value);end.value=Math.min(dataset.value.meta.endYear,end.value);
    } catch (e) {
      error.value = `后端数据加载失败，请检查 API 与数据库连接。${e instanceof Error ? e.message : ""}`;
    } finally {
      loading.value = false;
    }
  }
  function toggleCity(city: string) {
    if (selected.value.includes(city)) {
      if (selected.value.length > 1)
        selected.value = selected.value.filter((c) => c !== city);
    } else {
      selected.value = (dataset.value?.meta.cities ?? []).filter(
        (c) => c === city || selected.value.includes(c),
      );
    }
  }
  function focusPoint(city: string, year?: number) {
    pointFocus.value ??= {cities:[...selected.value],start:start.value,end:end.value};
    selected.value = [city];
    if (year && dataset.value && year >= dataset.value.meta.startYear && year <= dataset.value.meta.endYear)
      start.value = end.value = year;
  }
  function undoPointFocus() {
    if (!pointFocus.value) return;
    ({cities:selected.value,start:start.value,end:end.value} = pointFocus.value);
    pointFocus.value = null;
  }
  function reset() {
    chartPlan.value = null;
    sampleMode.value = "complete";
    pointFocus.value = null;
    start.value = dataset.value?.meta.defaultStart??2020;
    end.value = dataset.value?.meta.defaultEnd??2025;
    selected.value = ["重庆", "北京", "上海", "天津"];
    benchmark.value = false;
  }
  return {
    chartPlan,
    sampleMode,
    dataset,
    loading,
    error,
    start,
    end,
    selected,
    benchmark,
    dark,
    years,
    rows,
    latest,
    load,
    toggleCity,
    pointFocus,
    focusPoint,
    undoPointFocus,
    reset,
  };
});
