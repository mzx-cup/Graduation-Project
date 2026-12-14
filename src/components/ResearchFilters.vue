<script setup lang="ts">
import { computed } from "vue";
import { CalendarDays, Check, RotateCcw, SlidersHorizontal } from "lucide-vue-next";
import { modes, type summarizePanel } from "../domain/panel";
import { useDataStore } from "../store";
import { useUiStore } from "../ui";
import { colors } from "../utils";

defineProps<{ panel: ReturnType<typeof summarizePanel>; showMode: boolean }>();
const emit = defineEmits<{ pause: [] }>();
const store = useDataStore(), ui = useUiStore();
const allYears = computed(() => Array.from({ length: (store.dataset?.meta.endYear ?? 2025) - (store.dataset?.meta.startYear ?? 2020) + 1 }, (_, i) => (store.dataset?.meta.startYear ?? 2020) + i));
function startChanged(event: Event) {
  emit("pause");
  store.start = Number((event.target as HTMLSelectElement).value);
  if (store.end < store.start) store.end = store.start;
}
function endChanged(event: Event) {
  emit("pause");
  store.end = Number((event.target as HTMLSelectElement).value);
  if (store.start > store.end) store.start = store.end;
}
function applyWindow(start: number, end: number) {
  emit("pause");
  store.start = start;
  store.end = end;
  ui.notify(
    `已切换至 ${start}—${end} 年，${store.rows.length} 条城市年度观测`,
    "info",
  );
}
function resetFilters() {
  emit("pause");
  store.reset();
  ui.notify("已恢复四市与正式研究期", "info");
}
</script>
<template>
    <div v-if="store.pointFocus" class="point-filter-chip">
      图表筛选 · {{ store.selected.join('、') }} · {{ store.start }}—{{ store.end }}
      <button type="button" @click="store.undoPointFocus">撤销</button>
    </div>
    <section
      class="filter-bar glass"
      aria-label="分析筛选条件"
    >
      <div class="date-filter">
        <CalendarDays :size="16" /><span class="filter-label">年份范围</span>
        <div class="date-selects">
          <select
            aria-label="起始年份"
            :value="store.start"
            @change="startChanged"
          >
            <option v-for="y in allYears" :key="y" :value="y">
              {{ y }}
            </option></select
          ><span>—</span
          ><select
            aria-label="结束年份"
            :value="store.end"
            @change="endChanged"
          >
            <option v-for="y in allYears" :key="y" :value="y">
              {{ y }}
            </option></select
          >
        </div>
      </div>
      <div class="filter-divider"></div>
      <div class="city-filter">
        <span class="filter-label">观察城市</span>
        <div class="city-chips">
          <button
            v-for="city in store.dataset!.meta.cities"
            :key="city"
            :class="{ active: store.selected.includes(city) }"
            :style="{ '--city-color': colors[city] }"
            :aria-pressed="store.selected.includes(city)"
            :disabled="
              store.selected.length === 1 && store.selected[0] === city
            "
            @click="store.toggleCity(city)"
          >
            <span class="city-dot"></span>{{ city
            }}<Check v-if="store.selected.includes(city)" :size="11" />
          </button>
        </div>
      </div>
      <div class="filter-end">
        <button
          class="icon-button"
          title="重置筛选"
          aria-label="重置筛选"
          @click="resetFilters"
        >
          <RotateCcw :size="15" /></button
        ><span class="sample-count"
          ><SlidersHorizontal :size="13" />{{ store.rows.length }} 条观测</span
        >
      </div>
    </section>
    <div
      v-travel class="scope-presets"
      aria-label="研究时间预设"
    >
      <span>研究窗口</span
      ><button
        :class="{ active: store.start === 2020 && store.end === 2025 }"
        :aria-pressed="store.start === 2020 && store.end === 2025"
        @click="applyWindow(2020, 2025)"
      >
        2020—2025 <small>正式研究期</small>
      </button>
      <button
        v-if="(store.dataset?.meta.startYear ?? 2020) <= 2013"
        :class="{ active: store.start === 2013 && store.end === 2025 }"
        :aria-pressed="store.start === 2013 && store.end === 2025"
        @click="applyWindow(2013, 2025)"
      >
        2013—2025 <small>历史扩展</small>
      </button>
      <label v-if="showMode" class="sample-mode">指标卡口径
        <select v-model="store.sampleMode" class="mini-select" aria-label="指标卡口径">
          <option v-for="(label, key) in modes" :key="key" :value="key">{{ label }}</option>
        </select>
      </label>
    </div>
    <div class="coverage" :class="{ incomplete: panel.missing.length }">
      <span role="status">城市年度覆盖 <b>{{ panel.actual }} / {{ panel.expected }}</b> · {{ panel.coverage }}%</span>
      <details v-if="panel.missing.length">
        <summary>查看缺失的 {{ panel.missing.length }} 个年份</summary>
        <p v-for="item in panel.missing" :key="item.year">{{ item.year }} 年缺少 {{ item.absent.join("、") }}</p>
      </details>
      <span v-if="showMode && panel.missing.length">期末样本 · {{ panel.sampleLabel }}。仅首尾城市一致时计算累计变化。</span>
    </div>
</template>
