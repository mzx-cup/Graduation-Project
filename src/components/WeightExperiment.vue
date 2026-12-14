<script setup lang="ts">
import { computed, ref, watch } from "vue";
import type { ScoreKey } from "../types";
import { useDataStore } from "../store";
const props = defineProps<{labels:Record<string,string>}>();
const store = useDataStore();
const original = computed(()=>store.dataset!.meta.weights);
const keys = computed(()=>Object.keys(original.value) as ScoreKey[]);
const weights = ref({...original.value});
watch(original, w=>weights.value={...w});
const total = computed(()=>keys.value.reduce((n,k)=>n+weights.value[k],0));
const result = computed(()=>total.value ? store.latest.map(row=>({
  city:row.city, score:row.score,
  experiment:keys.value.reduce((n,k)=>n+row.normalized[k]*weights.value[k],0)/total.value,
})).sort((a,b)=>b.experiment-a.experiment):[]);
function equal() {
  for(const key of keys.value) weights.value[key]=1/keys.value.length;
}
</script>
<template>
  <section class="glass experiment">
    <h3>权重敏感性分析 · {{store.end}} 年</h3>
    <p>拖动相对权重，系统按总和自动换算成百分比。沿用正式模型的标准化值，实验不会写回正式得分。分差由未舍入得分计算。</p>
    <button class="button subtle" @click="equal">等权比较</button>
    <button class="button subtle" @click="weights={...original}">恢复熵权</button>
    <div class="weight-sliders">
      <label v-for="key in keys" :key="key">{{props.labels[key]}}
        <input type="range" min="0" max="1" step="0.001" v-model.number="weights[key]" :aria-label="props.labels[key]+'相对权重'"/>
        <b>{{total?(weights[key]/total*100).toFixed(1)+'%':'—'}}</b>
      </label>
    </div>
    <div v-if="result.length" class="table-scroll"><table class="data-table">
      <thead><tr><th>城市</th><th>正式得分</th><th>实验得分 ↓</th><th>分差</th></tr></thead>
      <tbody><tr v-for="r in result" :key="r.city"><td>{{r.city}}</td><td>{{r.score.toFixed(2)}}</td>
        <td>{{r.experiment.toFixed(2)}}</td><td>{{(r.experiment-r.score).toFixed(2)}}</td></tr></tbody>
    </table></div>
    <p v-else>{{total?"期末缺少观测。":"请至少给一项指标分配权重。"}}</p>
  </section>
</template>
