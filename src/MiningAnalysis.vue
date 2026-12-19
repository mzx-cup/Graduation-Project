<script setup lang="ts">
import { computed,ref,onMounted } from 'vue';
import type { EChartsOption } from 'echarts';
import { Download,Info,Network,RefreshCw } from 'lucide-vue-next';
import { api } from './api';
import type { ClusteringResult } from './types';
import { useDataStore } from './store';
import { useUiStore } from './ui';
import { base } from './charts';
import { downloadText,csvCell,fmt } from './utils';
import ChartCard from './components/ChartCard.vue';
import ChartView from './components/ChartView.vue';
import ResearchSuggestions from './components/ResearchSuggestions.vue';
const store=useDataStore(),ui=useUiStore(),model=ref<ClusteringResult>(),error=ref(''),population=ref('全部');
const clusterOrigin = {label: "Spark MLlib 聚类结果 · 2020—2025 年四市观测", url: new URL("#/mining", location.href).href};
const palette=['#6496f5','#a184e7','#53b89e','#efa45e'];
async function load(){try{model.value=await api('/api/analysis/clusters');error.value='';}catch(e){error.value=e instanceof Error?e.message:'模型结果读取失败';}}
onMounted(load);
const points=computed(()=>model.value?.points.filter(p=>population.value==='全部'||p.population===population.value)??[]);
const scatter=computed<EChartsOption>(()=>({...base(store.dark),grid:{top:38,left:25,right:30,bottom:40,containLabel:true},tooltip:{...(base(store.dark).tooltip as object),trigger:'item',formatter:(p:any)=>`${p.value[2]} · ${p.value[3]} · ${p.value[4]}<br/>簇 ${p.seriesIndex+1}<br/>收入 ${fmt(p.value[0])} 元<br/>消费 ${fmt(p.value[1])} 元`},xAxis:{...(base(store.dark).yAxis as object),name:'人均收入 / 元',nameLocation:'middle',nameGap:30},yAxis:{...(base(store.dark).yAxis as object),name:'人均消费 / 元'},series:model.value?.clusters.map((c,i)=>({name:`簇 ${c.cluster+1}`,type:'scatter',symbolSize:12,itemStyle:{color:palette[i],opacity:.85,borderColor:'rgba(255,255,255,.8)',borderWidth:1.5},data:points.value.filter(p=>p.cluster===c.cluster).map(p=>[p.income,p.consumption,p.city,p.year,p.population])}))??[]}));
const scores=computed<EChartsOption>(()=>({...base(store.dark),legend:{show:false},xAxis:{...(base(store.dark).xAxis as object),data:model.value?.candidates.map(c=>`k = ${c.k}`)},yAxis:{...(base(store.dark).yAxis as object),min:0,max:1},series:[{type:'bar',barMaxWidth:55,label:{show:true,position:'top',formatter:(p:any)=>p.value.toFixed(3),color:store.dark?'#b8c7e3':'#7c8ea9'},data:model.value?.candidates.map(c=>({value:c.silhouette,itemStyle:{color:c.k===model.value?.selectedK?'#7c9ff0':'#c7d5ee',borderRadius:[7,7,0,0]}}))??[]}]}));
const clusterOptions=computed<EChartsOption>(()=>({...base(store.dark),legend:{bottom:0},
  xAxis:{type:'category',data:model.value?.clusters.map(c=>'簇 '+(c.cluster+1)) ?? []},
  yAxis:{type:'value'},tooltip:{trigger:'axis'},
  series:['城镇','农村'].map(name=>({name,type:'bar',stack:'population',data:model.value?.clusters.map(c=>points.value.filter(p=>p.cluster===c.cluster&&p.population===name).length)??[]})),
}));
const expenseOptions=computed<EChartsOption>(()=>({...base(store.dark),
  xAxis:{type:'category',data:model.value?.clusters.map(c=>'簇 '+(c.cluster+1)) ?? []},yAxis:{type:'value',name:'消费率 %'},
  tooltip:{trigger:'axis'},series:[{type:'bar',name:'消费率算术平均',data:model.value?.clusters.map(c=>{
    const rows=points.value.filter(p=>p.cluster===c.cluster);
    return rows.length ? Number((rows.reduce((sum,p)=>sum+p.consumption_rate,0)/rows.length).toFixed(2)) : null;
  })??[]}]}));
const paths = computed(()=>{
  const groups = new Map<string,ClusteringResult["points"]>();
  for(const p of points.value) {
    const key=p.city+" · "+p.population;
    if(!groups.has(key)) groups.set(key,[]);
    groups.get(key)!.push(p);
  }
  return [...groups].map(([name,group])=>{
    const values=Array.from({length:6},(_,i)=>group.find(p=>p.year===2020+i)?.cluster);
    const changes=values.filter((v,i)=>i && v!=null && values[i-1]!=null && v!==values[i-1]).length;
    return {name,values,changes};
  });
});
function exportModel(){if(!model.value)return;const rows=[['城市','年份','城乡','收入_元','消费_元','消费率_%','聚类编号'],...points.value.map(p=>[p.city,p.year,p.population,p.income,p.consumption,p.consumption_rate,p.cluster+1])];downloadText('探索性聚类结果_2020-2025.csv','\ufeff'+rows.map(r=>r.map(csvCell).join(',')).join('\r\n'),'text/csv;charset=utf-8');ui.notify('聚类结果已生成，模型标签不计入原始样本数');}
</script>
<template><main class="workspace mining-workspace"><section class="page-intro"><div><div class="eyebrow"><span></span>EXPLORATORY DATA MINING</div><h1>从相似的收支，发现不同的生活</h1><p>真实 Spark MLlib 聚类结果 · 聚类训练窗口 2020—2025 年（模型固定参数；研究数据覆盖 2013—2025 年）</p></div><div class="intro-actions"><button class="button subtle" @click="load"><RefreshCw :size="14"/>刷新</button><button class="button primary" @click="exportModel"><Download :size="14"/>导出聚类结果</button></div></section><div v-if="error" class="notice glass"><Info :size="18"/><p>{{error}}</p></div><template v-if="model"><section class="notice glass"><Info :size="19"/><p><strong>探索性分组，不是因果或预测。</strong> 模型使用 {{model.sampleCount}} 条城市—年度—城乡观测，存在时序相关；它们不等于 {{model.sampleCount}} 户独立住户，更不等于 8000 条有效样本。显示筛选不会重新训练模型。</p></section><section class="data-summary"><article class="glass"><Network :size="21"/><div><strong>{{model.sampleCount}} <small>条</small></strong><span>模型输入观测</span></div></article><article class="glass"><Network :size="21"/><div><strong>{{model.selectedK}} <small>簇</small></strong><span>符合最小簇规模的优选 k</span></div></article><article class="glass"><Network :size="21"/><div><strong>{{model.silhouette.toFixed(3)}}</strong><span>轮廓系数 · 非准确率</span></div></article><article class="glass"><Network :size="21"/><div><strong>42</strong><span>固定随机种子</span></div></article></section><div class="dashboard-grid analysis-grid"><ChartCard class="span-8 tall-card" :title="`${population}居民的收入消费分组`" subtitle="颜色表示模型聚类，悬停查看城市与年度"><template #actions><select v-model="population" class="mini-select" aria-label="聚类显示城乡"><option>全部</option><option>城镇</option><option>农村</option></select></template><ChartView :origin="clusterOrigin" :option="scatter" label="模型收支聚类散点图" :context="`2020—2025 · 四市训练样本 · 当前显示：${population}`" unit="元/人（名义）"/></ChartCard><ChartCard class="span-4 tall-card" title="候选聚类数量比较" subtitle="k=2、3、4，同一标准化输入比较"><ChartView :origin="clusterOrigin" :option="scores" label="聚类轮廓系数比较" context="2020—2025 · 48条训练观测" unit="轮廓系数 [-1,1]"/><template #footer>优先轮廓系数更高且每簇不少于2条的模型</template></ChartCard></div><div class="dashboard-grid">
  <ChartCard class="span-6" title="各簇城乡构成" subtitle="跟随城乡筛选，可通过图例切换"><ChartView :origin="clusterOrigin" :option="clusterOptions" label="各簇城乡构成" :context="'2020—2025 · 四市训练样本 · 当前显示：' + population" unit="条"/></ChartCard>
  <ChartCard class="span-6" title="各簇平均消费率" subtitle="筛选后观测的简单均值"><ChartView :origin="clusterOrigin" :option="expenseOptions" label="各簇平均消费率" :context="'2020—2025 · 四市训练样本 · 当前显示：' + population" unit="%"/></ChartCard>
</div>
<section class="glass experiment">
  <h3>聚类迁移 · 训练窗口 2020—2025</h3>
  <p>同一城市与人群相邻年度的簇编号不同记为一次迁移。编号只区分类别，不代表收入水平高低。</p>
  <div class="table-scroll"><table class="data-table">
    <thead><tr><th>城市 · 人群</th><th v-for="n in 6" :key="n">{{2019+n}}</th><th>迁移次数</th></tr></thead>
    <tbody><tr v-for="path in paths" :key="path.name"><td>{{path.name}}</td>
      <td v-for="(v,i) in path.values" :key="i"><span v-if="v!=null"><i class="city-dot" :style="{background:palette[v]}"></i> 簇 {{v+1}}</span><span v-else>—</span></td>
      <td>{{path.changes}}</td></tr></tbody>
  </table></div>
</section>
<section class="glass model-details"><header class="card-head"><div><h3>模型如何运行</h3><p>{{model.algorithm}} · {{model.standardization}}</p></div></header><div class="research-tags"><span v-for="f in model.features" :key="f">{{f}}</span></div><p>收入、消费、消费率先做标准化，再执行 KMeans。使用全部研究期样本进行探索性分组，不报告虚构的训练/测试准确率。二维散点只展示收入与消费两个维度，模型实际使用三项特征。</p><div class="table-scroll"><table class="data-table"><thead><tr><th>分组</th><th>观测数</th><th>收入均值 / 元</th><th>消费均值 / 元</th><th>消费率均值</th><th>城乡构成</th></tr></thead><tbody><tr v-for="c in model.clusters" :key="c.cluster"><td><span class="city-dot" :style="{background:palette[c.cluster]}"></span>簇 {{c.cluster+1}}</td><td>{{c.count}}</td><td>{{fmt(c.income)}}</td><td>{{fmt(c.consumption)}}</td><td>{{c.consumptionRate.toFixed(2)}}%</td><td>{{Object.entries(c.populationCounts).map(([k,v])=>`${k} ${v}`).join(' / ')}}</td></tr></tbody></table></div><p class="small-print muted">{{model.limitations.join('。')}}。</p><RouterLink to="/pipeline" class="text-link">查看对应 Spark 清洗与发布记录 →</RouterLink></section><ResearchSuggestions/></template></main></template>
