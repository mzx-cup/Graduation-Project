<script setup lang="ts">
import { ref, computed } from "vue";
import { metricDefs } from "../domain/panel";
import { useDataStore } from "../store";
import { fmt } from "../utils";
const store = useDataStore(),
  index = ref<number | string>(""),
  metric = ref(metricDefs[0].key);
const comparisons = computed(() =>
  store.selected.flatMap((city) => {
    const value = (year: number) =>
      store.rows.find((r) => r.year === year && r.city === city)?.[
        metric.value
      ];
    const a = value(store.start),
      b = value(store.end),
      i = Number(index.value);
    if (
      !a ||
      b == null ||
      store.start === store.end ||
      !Number.isFinite(i) ||
      i <= 0
    )
      return [];
    return [
      {
        city,
        a,
        b,
        adjusted: (b * 100) / i,
        growth: ((b * 100) / i / a - 1) * 100,
      },
    ];
  }),
);
</script>
<template>
  <details class="glass experiment">
    <summary>购买力情景试算 · {{ store.start }} 年价格</summary>
    <p>
      仅作假设比较。请填写期末相对期初的累计价格指数，期初为
      100，所有城市共用这一假设。期末折算值 = 期末名义值 × 100 ÷
      指数。不会写入正式数据。
    </p>
    <div class="board-actions">
      <select v-model="metric" aria-label="试算指标">
        <option v-for="m in metricDefs" :key="m.key" :value="m.key">
          {{ m.label }}
        </option>
      </select>
      <label
        >累计价格指数
        <input
          type="number"
          min="0.01"
          step="any"
          placeholder="例如 110"
          v-model="index"
      /></label>
    </div>
    <p v-if="!comparisons.length">
      请选择至少两个年份并输入正指数，仅展示首尾都有数据的城市。
    </p>
    <div class="table-scroll" v-else>
      <table class="data-table">
        <thead>
          <tr>
            <th>城市</th>
            <th>期初（元/人）</th>
            <th>期末（元/人）</th>
            <th>折算后（元/人）</th>
            <th>折算后累计变化</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in comparisons" :key="r.city">
            <td>{{ r.city }}</td>
            <td>{{ fmt(r.a) }}</td>
            <td>{{ fmt(r.b) }}</td>
            <td>{{ fmt(r.adjusted, 2) }}</td>
            <td>{{ fmt(r.growth, 2) }}%</td>
          </tr>
        </tbody>
      </table>
    </div>
  </details>
</template>
