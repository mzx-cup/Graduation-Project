<script setup lang="ts">
import { computed, ref } from "vue";
import type { EChartsOption } from "echarts";
import ChartCard from "./ChartCard.vue";
import ChartView from "./ChartView.vue";
import { useDataStore } from "../store";
import type { RecordRow } from "../types";

const props = defineProps<{ topic: string }>();
const store = useDataStore();
const group = ref<"urban" | "rural">("rural");
const shade = computed(() => store.dark ? "#aebfda" : "#536b88");
const field = computed<keyof RecordRow>(() => props.topic === "income" ? group.value + "Income" as keyof RecordRow
  : props.topic === "consumption" ? group.value + "Consumption" as keyof RecordRow
  : props.topic === "gap" ? "incomeGap" : "score");
const points = (city: string) => store.rows.filter((r) => r.city === city).sort((a, b) => a.year - b.year);
const axis = computed(() => ({ axisLabel: {color: shade.value} }));
const common = computed<EChartsOption>(() => ({
  tooltip: { trigger: "axis", confine: true },
  legend: { bottom: 0, textStyle: {color: shade.value} },
  grid: {top: 25, bottom: 50, left: 62, right: 24},
  color: ["#4b97ff", "#38bfa8", "#bd87ed", "#eca557"],
}));
const correlation = (rows: RecordRow[]) => {
  const a = rows.map(r => Number(r[group.value === "urban" ? "urbanIncome" : "ruralIncome"]));
  const b = rows.map(r => Number(r[group.value === "urban" ? "urbanConsumption" : "ruralConsumption"]));
  if (a.length < 3) return null;
  const mean = (values: number[]) => values.reduce((x, y) => x+y, 0) / values.length;
  const da = a.map(x => x-mean(a)), db = b.map(x => x-mean(b));
  const denom = Math.hypot(...da) * Math.hypot(...db);
  return denom ? Number((da.reduce((sum, x, i) => sum + x*db[i]!, 0)/denom).toFixed(4)) : null;
};
const firstTitle = computed(() => props.topic === "correlation" ? "各城市收入与消费相关系数"
  : props.topic === "gap" ? "城乡收入绝对差的年度变化"
  : props.topic === "evaluation" ? "综合得分历年迁移" : "各城增长指数");
const secondTitle = computed(() => props.topic === "correlation" ? "消费率与收入配对"
  : props.topic === "gap" ? "各城收入比与消费比"
  : props.topic === "evaluation" ? "各城市标准化指标构成" : "起止年份同口径对比");
const first = computed<EChartsOption>(() => {
  const cities = store.selected;
  if (props.topic === "correlation") return {
    ...common.value, legend: {show:false}, xAxis: {type:"category", data:cities, ...axis.value},
    yAxis: {type:"value", min:-1,max:1,...axis.value},
    series: [{type:"bar", name:"皮尔逊 r", data:cities.map(c=>correlation(points(c)))}],
  };
  const index = props.topic === "income" || props.topic === "consumption";
  return {...common.value, xAxis: {type:"category", data:store.years, ...axis.value}, yAxis:{type:"value",scale:true,...axis.value},
    dataZoom: [{type:"inside", zoomOnMouseWheel:"ctrl"}],
    series: cities.map(city => {
      const rows = points(city);
      const base = Number(rows[0]?.[field.value]);
      return {type:"line",name:city,data:store.years.map(year => {
        const row = rows.find(x=>x.year===year);
        return row ? index ? (base > 0 ? Number((Number(row[field.value])/base*100).toFixed(2)) : null) : Number(row[field.value]) : null;
      })};
    }),
  };
});
const second = computed<EChartsOption>(() => {
  if (props.topic === "correlation") return {
    ...common.value, tooltip: {trigger:"item"}, xAxis:{type:"value",scale:true,name:"收入",...axis.value},
    yAxis:{type:"value",scale:true,name:"消费率 %",...axis.value},
    dataZoom:[{type:"inside", zoomOnMouseWheel:"ctrl"}],
    series: store.selected.map(city => ({type:"scatter",name:city,data:points(city).map(r => ({
      name: city + " · " + r.year,
      value: group.value==="urban" ? [r.urbanIncome,r.urbanRate] : [r.ruralIncome,r.ruralRate],
    }))})),
  };
  const cities = store.selected;
  const current = (city:string) => store.latest.find(r=>r.city===city);
  const keys = ["urbanIncome","ruralIncome","urbanConsumption","ruralConsumption","incomeRatio","consumptionRatio"] as const;
  const series = props.topic === "evaluation" ? keys.map((key,i) => ({type:"bar" as const,name:["城镇收入","农村收入","城镇消费","农村消费","收入比","消费比"][i],data:cities.map(c=>current(c)?.normalized[key] ?? null)}))
    : props.topic === "gap" ? (["incomeRatio","consumptionRatio"] as const).map((key,i)=>({type:"bar" as const,name:i?"消费比":"收入比",data:cities.map(c=>current(c)?.[key] ?? null)}))
    : [store.start,store.end].map(year=>({type:"bar" as const,name:String(year),data:cities.map(c=>Number(points(c).find(row=>row.year===year)?.[field.value]) || null)}));
  return {...common.value,xAxis:{type:"category",data:cities,...axis.value},yAxis:{type:"value",...axis.value},series};
});
</script>
<template>
  <section class="topic-charts">
    <div class="topic-charts-heading"><h2>进一步比较</h2>
      <label v-if="['income','consumption','correlation'].includes(topic)">城乡 <select v-model="group"><option value="urban">城镇</option><option value="rural">农村</option></select></label>
    </div>
    <div class="dashboard-grid">
      <ChartCard class="span-6" :title="firstTitle" :subtitle="topic === 'income' || topic === 'consumption' ? '以区间首个有值年份为 100，Ctrl + 滚轮缩放' : topic === 'correlation' ? '至少三个同年配对观测' : '跟随顶部城市和年份筛选'">
        <ChartView :option="first" :label="firstTitle" :unit="topic === 'correlation' ? '皮尔逊 r' : topic === 'gap' ? '元/人' : topic === 'evaluation' ? '分' : '指数（基期=100）'" />
      </ChartCard>
      <ChartCard class="span-6" :title="secondTitle" :subtitle="topic === 'evaluation' ? '各项为标准化得分，可点击图例筛选' : '悬停查看数值，点击图例筛选'">
        <ChartView :option="second" :label="secondTitle" :unit="topic === 'gap' ? '倍' : topic === 'evaluation' ? '标准化得分' : topic === 'correlation' ? '横轴元/人、纵轴%' : '元/人'" />
      </ChartCard>
    </div>
  </section>
</template>
