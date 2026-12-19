<script setup lang="ts">
import { computed } from "vue";
import { ArrowUpRight, ChartNoAxesCombined } from "lucide-vue-next";
import { incomeEvidence } from "../domain/panel";
import { useDataStore } from "../store";
import { fmt } from "../utils";

const store = useDataStore();
const evidence = computed(() => incomeEvidence(store.rows, store.selected, store.start, store.end));
const finding = computed(() => {
  const rows = evidence.value;
  if (!rows.length) return store.start === store.end
    ? "当前为单年观察，选择两个不同年份可比较城乡收入差距。"
    : "首尾年份没有共同城市，可切换到任务书研究期（2013—2025）查看差距变化。";
  const n = rows.filter(r => r.opposite).length;
  const who = rows.length === 1 ? rows[0].city : rows.length === 4 ? "四市" : rows.map(r => r.city).join("、");
  if (n === rows.length) return who + "城乡收入比下降，但人均收入绝对差额扩大。";
  if (n) return rows.filter(r => r.opposite).map(r => r.city).join("、") + "的城乡收入比下降，绝对差额扩大。";
  const count = rows.filter(r => r.b.incomeRatio < r.a.incomeRatio).length;
  return rows.length + " 个可比城市中，" + count + " 个城乡收入比下降，" +
    rows.filter(r => r.delta > 0).length + " 个收入绝对差额扩大。";
});
</script>

<template>
  <section class="finding glass" aria-label="核心研究发现">
    <div class="finding-row">
      <ChartNoAxesCombined :size="22" />
      <strong>{{ finding }}</strong>
      <RouterLink to="/gap">城乡差距 <ArrowUpRight :size="15" /></RouterLink>
    </div>
    <details v-if="evidence.length">
      <summary>查看计算依据 · {{ store.start }}—{{ store.end }} · 首尾共有 {{ evidence.length }} 城</summary>
      <div class="table-scroll">
        <table class="data-table">
          <thead><tr><th>城市</th><th>{{ store.start }} 收入比</th><th>{{ store.end }} 收入比</th>
            <th>{{ store.start }} 差额</th><th>{{ store.end }} 差额</th><th>差额变化</th></tr></thead>
          <tbody><tr v-for="r in evidence" :key="r.city">
            <td>{{ r.city }}</td><td>{{ r.a.incomeRatio.toFixed(3) }}</td><td>{{ r.b.incomeRatio.toFixed(3) }}</td>
            <td>{{ fmt(r.a.incomeGap, 1) }}</td><td>{{ fmt(r.b.incomeGap, 1) }}</td>
            <td>{{ r.delta > 0 ? "+" : "" }}{{ fmt(r.delta, 1) }}</td>
          </tr></tbody>
        </table>
      </div>
      <p>收入比 = 城镇收入 ÷ 农村收入（倍）。差额 = 城镇收入 − 农村收入（名义元 / 人）。仅比较首尾两年，不能据此判断逐年走势。</p>
    </details>
  </section>
</template>
