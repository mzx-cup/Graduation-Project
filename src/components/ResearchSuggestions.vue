<script setup lang="ts">
import { computed } from 'vue';
import { ArrowUpRight } from 'lucide-vue-next';
import { useDataStore } from '../store';
import { fmt } from '../utils';
const store=useDataStore();
const suggestions=computed(()=>{
  const data=store.dataset;if(!data)return [];
  const year=data.meta.endYear,latest=data.records.filter(r=>r.year===year);
  const income=[...latest].sort((a,b)=>b.incomeRatio-a.incomeRatio)[0]!;
  const spending=[...latest].sort((a,b)=>b.consumptionRatio-a.consumptionRatio)[0]!;
  const rate=[...latest].sort((a,b)=>b.ruralRate-a.ruralRate)[0]!;
  const food=data.structure.filter(r=>r.year===2024&&r.kind==='consumption'&&r.group==='农村'&&r.category==='食品烟酒').map(s=>({...s,share:100*s.value/data.records.find(r=>r.city===s.city&&r.year===s.year)!.ruralConsumption})).sort((a,b)=>b.share-a.share)[0]!;
  const source=(id:number|undefined)=>data.sources.find(s=>s.id===id)?.url;
  return [
    {title:'优先评估农村就业与技能支持',evidence:`${year} 年，${income.city}城乡收入比为 ${income.incomeRatio.toFixed(2)}，为四市最高。`,advice:'将农村就业渠道、职业技能和收入来源作为后续调研重点，再评估具体支持措施。收入比不能直接识别差距的成因。',urls:[source(income.sourceIds[0]),source(income.sourceIds[2])],route:'/gap'},
    {title:'将消费差距与公共服务一起研究',evidence:`${year} 年，${spending.city}城乡消费比为 ${spending.consumptionRatio.toFixed(2)}，为四市最高。`,advice:'结合区县交通、医疗和消费供给资料，评估农村公共服务的可及性；需要更多证据后才能确定支出优先次序。',urls:[source(spending.sourceIds[1]),source(spending.sourceIds[3])],route:'/consumption'},
    {title:'按食品支出占比识别调研重点',evidence:`2024 年，${food.city}农村食品烟酒支出占比为 ${food.share.toFixed(2)}%，为四市农村最高。`,advice:'建议补充当地食品价格和家庭规模资料，评估基本生活支持需求。食品占比不能单独用于判断生活质量或认定贫困。',urls:[source(food.sourceId)],route:'/consumption'},
    {title:'评估消费承受能力时补充储蓄信息',evidence:`${year} 年，${rate.city}农村消费率为 ${rate.ruralRate.toFixed(2)}%，人均消费 ${fmt(rate.ruralConsumption)} 元，为四市农村消费率最高。`,advice:'结合储蓄、负债、价格与转移收入进一步核实消费韧性，避免只依靠年度消费率提出刺激消费措施。',urls:[source(rate.sourceIds[2]),source(rate.sourceIds[3])],route:'/correlation'},
  ];
});
</script>
<template><section class="suggestions-section"><div class="section-caption"><span>四条研究建议 · 随数据库版本更新证据</span><span>描述性证据，建议需结合进一步调研</span></div><div class="suggestion-grid"><article v-for="(item,i) in suggestions" :key="item.title" class="glass suggestion-card"><span class="suggestion-number">0{{i+1}}</span><h3>{{item.title}}</h3><p class="suggestion-evidence">{{item.evidence}}</p><p>{{item.advice}}</p><footer><RouterLink :to="item.route" class="text-link">回到相关图表 <ArrowUpRight :size="12"/></RouterLink><span><a v-for="(url,j) in item.urls" :key="j" :href="url" class="text-link" target="_blank" rel="noopener noreferrer">来源{{j+1}} </a></span></footer></article></div></section></template>
