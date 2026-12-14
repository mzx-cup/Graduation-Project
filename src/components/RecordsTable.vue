<script setup lang="ts">
import { computed, nextTick, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { useVueTable, getCoreRowModel, getSortedRowModel, type SortingState, type ColumnDef } from "@tanstack/vue-table";
import { ChevronLeft, ChevronRight, Download, Plus, X, SlidersHorizontal } from "lucide-vue-next";
import { measures, matches, rowId, matrix, planConditions, type Measure, type Condition } from "../domain/explorer";
import { colors, fmt } from "../utils";
import { metricTrend } from "../charts";
import { sourceUrl } from "../pointDetails";
import { useDataStore } from "../store";
import { useUiStore } from "../ui";
import NamedViews from "./NamedViews.vue";
import {move} from "../domain/board";
import ChartView from "./ChartView.vue";
import ChartCard from "./ChartCard.vue";
import type { RecordRow } from "../types";

const emit = defineEmits<{ export: [rows: RecordRow[]] }>();
const store = useDataStore(), ui = useUiStore(), router = useRouter();
const query = ref(""), page = ref(1), size = ref(12), expanded = ref("");
const mode = ref<"明细"|"透视"|"图表">("明细");
const conditions = ref<Condition[]>([]);
const selected = ref<string[]>([]);
const sorting = ref<SortingState>([{id:"year",desc:false}]);
const columns: ColumnDef<RecordRow>[] = ["city","year",...measures.map(m => m.key)].map(key=>({
  accessorKey:key, id:key, sortDescFirst:false,
}));
const visible = ref<Measure[]>(measures.slice(0,5).map(m=>m.key));
const metric = ref<Measure>("incomeRatio");
const current = computed(()=>measures.find(m=>m.key===metric.value)!);
const shown = computed(()=>visible.value.map(k=>measures.find(m=>m.key===k)!));
const fields = computed(()=>[{key:"city",label:"城市"},{key:"year",label:"年份"},...shown.value]);
const filtered = computed(()=>store.rows.filter(r=>matches(r,query.value,conditions.value)));
const table = useVueTable({
  get data(){ return filtered.value; }, columns, getRowId: rowId,
  state:{ get sorting(){ return sorting.value; } },
  onSortingChange: update => { sorting.value = typeof update === "function" ? update(sorting.value) : update; },
  getCoreRowModel:getCoreRowModel(), getSortedRowModel:getSortedRowModel(),
});
const rows = computed(()=>table.getRowModel().rows.map(r=>r.original));
const pages = computed(()=>Math.max(1,Math.ceil(rows.value.length/size.value)));
const paged = computed(()=>rows.value.slice((page.value-1)*size.value,page.value*size.value));
const chosen = computed(()=>rows.value.filter(r=>selected.value.includes(rowId(r))));
const analysis = computed(()=>chosen.value.length ? chosen.value : rows.value);
const all = computed(()=>rows.value.length>0 && chosen.value.length===rows.value.length);
const pivot = computed(()=>matrix(analysis.value,store.years,metric.value));
const kind = ref<"line"|"bar">("line");
const axis = ref<"year"|"city">("year");
function dropMetric(e: DragEvent) {
  const key=e.dataTransfer?.getData("text/plain");
  const m=measures.find(item=>item.key===key);
  if(m) metric.value=m.key;
}
function dropAxis(e: DragEvent) {
  const key=e.dataTransfer?.getData("text/plain");
  if(key==="city"||key==="year") axis.value=key;
}
const chart = computed(()=>{
  const option = metricTrend(analysis.value,pivot.value.map(p=>p.city),store.years,metric.value,store.dark,current.value.unit==="%");
  if(axis.value==="city") {
    option.xAxis={type:"category",data:pivot.value.map(p=>p.city)};
    option.yAxis={type:"value",scale:false};
    option.legend={type:"scroll"};
    option.series=store.years.flatMap((year,index)=>{
      const data=pivot.value.map(r=>r.values[index]);
      return data.every(v=>v===null) ? [] : [{type:"bar" as const, name:String(year), data, barMaxWidth:38}];
    });
    return option;
  }
  if(kind.value==="bar") {
    option.xAxis={type:"category",data:store.years,boundaryGap:true};
    option.yAxis={type:"value",scale:false};
    if(Array.isArray(option.series)) option.series=option.series.map(s=>({
      type:"bar" as const,name:s.name, data:(s as {data:number[]}).data,barMaxWidth:42,
      itemStyle:{color:colors[String(s.name)]}
    }));
  }
  return option;
});
const summary = computed(()=>{
  const vs = analysis.value.map(r=>r[metric.value]);
  return vs.length ? [Math.min(...vs), vs.reduce((a,b)=>a+b,0)/vs.length, Math.max(...vs)] : [];
});
const maxima = computed(()=>Object.fromEntries(measures.map(m=>[m.key, Math.max(1,...rows.value.map(r=>Math.abs(r[m.key])))])));
function display(n:number|null,key:Measure) {
  return n===null ? "—" : fmt(n,key.endsWith("Ratio") ? 3 : key.endsWith("Rate") ? 2 : Number.isInteger(n) ? 0 : 1);
}
function bar(n:number,key:Measure) {
  const percent = Math.abs(n)/maxima.value[key]*100;
  return {backgroundImage:`linear-gradient(to right, var(--hover) ${percent}%, transparent ${percent}%)`};
}
function sortMark(key:string) {
  const i = sorting.value.findIndex(s=>s.id===key);
  return i<0 ? "↕" : (sorting.value[i].desc?"↓":"↑") + (sorting.value.length>1?i+1:"");
}
watch(filtered, () => { page.value=1; expanded.value=""; selected.value=[]; });
watch([sorting,size],()=>page.value=1);
watch(visible,()=>{sorting.value=sorting.value.filter(s=>s.id==="year"||s.id==="city"||visible.value.includes(s.id as Measure));});
function focus(row: RecordRow) {
  store.focusPoint(row.city,row.year);
  void router.push("/overview");
}
function reset() {
  widths.value={};multi.value=false;transpose.value=false;
  conditions.value=[]; query.value=""; selected.value=[]; mode.value="明细";
  sorting.value=[{id:"year",desc:false}]; visible.value=measures.slice(0,5).map(m=>m.key);
  metric.value="incomeRatio"; kind.value="line";axis.value="year";undo.value=null;page.value=1; size.value=12;
}
const undo = ref<null|(()=>void)>(null);
watch(()=>store.chartPlan, plan=>{
  if (!plan) return;
  const previous = {start:store.start,end:store.end,selected:[...store.selected],pointFocus:store.pointFocus};
  const prior = {mode:mode.value, metric:metric.value, kind:kind.value, axis:axis.value, query:query.value, conditions:conditions.value};
  undo.value = () => {
    Object.assign(store,previous);
    mode.value=prior.mode;metric.value=prior.metric;kind.value=prior.kind;axis.value=prior.axis;
    query.value=prior.query;conditions.value=prior.conditions;undo.value=null;
  };
  store.pointFocus=null;store.start=plan.start;store.end=plan.end;store.selected=plan.cities;
  query.value="";conditions.value=planConditions(plan);metric.value=plan.metric;
  axis.value="year";kind.value=plan.kind;mode.value="图表";store.chartPlan=null;
  void nextTick(()=>document.querySelector(".explorer")?.scrollIntoView({block:"start",behavior:"instant"}));
}, {immediate:true});
const widths=ref<Record<string,number>>({});
const multi=ref(false), transpose=ref(false);
const dimensions=computed(()=>transpose.value?pivot.value.map(r=>r.city):store.years);
const groups=computed(()=>transpose.value?store.years:pivot.value.map(r=>r.city));
const grid=computed(()=>groups.value.flatMap(group=>(multi.value?shown.value:[current.value]).map(m=>{
  const cells=dimensions.value.map(dim=>{
    const city=String(transpose.value?dim:group),year=Number(transpose.value?group:dim);
    return {city,year,value:analysis.value.find(r=>r.city===city&&r.year===year)?.[m.key]??null};
  });
  const values=cells.flatMap(c=>c.value===null?[]:[c.value]);
  return {group,m,cells,mean:values.length?values.reduce((a,b)=>a+b,0)/values.length:null};
})));
let dragKey="", origin=0;
function reorder(key:string) {
  if(dragKey) visible.value=move(visible.value,visible.value.indexOf(dragKey as Measure),visible.value.indexOf(key as Measure));
  dragKey="";
}
function resize(key:string,width:number){
  widths.value[key]=Math.min(480,Math.max(116,width));
}
function begin(e:PointerEvent) {
  const handle=e.currentTarget as HTMLElement;
  handle.setPointerCapture(e.pointerId);
  origin=handle.parentElement!.offsetWidth-e.clientX;
}
function capture(){
  return {widths:widths.value,multi:multi.value,transpose:transpose.value,query:query.value,conditions:conditions.value,
      visible:visible.value,metric:metric.value,sorting:sorting.value,start:store.start,end:store.end,
      cities:store.selected, axis:axis.value, kind:kind.value, mode:mode.value, version:store.dataset?.meta.datasetVersion};
}
function restore(payload:unknown) {
  try {
    const s=payload as ReturnType<typeof capture>;
    const meta = store.dataset!.meta;
    if (s.version!==meta.datasetVersion) return ui.notify("发布版本已变更，请重新保存视图","info");
    const valid = (key:string) => measures.some(m=>m.key===key);
    if (!Array.isArray(s.cities) || !s.cities.length || !s.cities.every((c:string)=>meta.cities.includes(c)) ||
        !Number.isInteger(s.start)|| !Number.isInteger(s.end)||s.start<meta.startYear||s.end>meta.endYear||s.start>s.end ||
        !Array.isArray(s.visible)|| !s.visible.length|| !s.visible.every(valid) || !valid(s.metric) ||
        !Array.isArray(s.conditions)|| !s.conditions.every((c:Condition)=>valid(c.key)) ||
        !Array.isArray(s.sorting)|| !s.sorting.every((c:{id:string})=>["city","year"].includes(c.id)||valid(c.id)) ||
        !["明细","透视","图表"].includes(s.mode)||typeof s.query!=="string") throw Error();
    store.pointFocus=null;store.start=s.start;store.end=s.end;store.selected=s.cities;
    widths.value={};
    for(const [key,w] of Object.entries(s.widths??{})) if(valid(key)&&Number.isFinite(w))resize(key,w);
    multi.value=s.multi===true;transpose.value=s.transpose===true;
    selected.value=[];page.value=1;
    conditions.value=s.conditions;query.value=s.query;visible.value=s.visible;
    sorting.value=s.sorting;metric.value=s.metric;mode.value=s.mode;axis.value=s.axis==="city"?"city":"year";kind.value=s.kind==="bar"?"bar":"line";
    ui.notify("已恢复保存的视图");
  } catch { ui.notify("视图无法读取，请重新保存","info"); }
}
</script>
<template>
  <section class="explorer" aria-label="收支数据探索">
    <div class="explore-tools">
      <div v-travel class="view-switch">
        <button v-for="v in (['明细','透视','图表'] as const)" :key="v" :aria-pressed="mode===v" @click="mode=v">{{ v }}</button>
      </div>
      <select v-if="mode==='图表' && axis==='year'" v-model="kind" aria-label="图表类型">
        <option value="line">折线图</option><option value="bar">柱状图</option>
      </select>
      <button v-if="undo" @click="undo()">撤销小蓝筛选</button>
      <input v-model="query" type="search" placeholder="搜索城市或年份" aria-label="搜索数据" />
      <button @click="conditions.push({key:metric,op:'gt',value:''})"><Plus :size="14" />添加筛选</button>
      <NamedViews storage="urban-rural:explorer:v2" legacy="urban-rural:explorer:v1" :version="store.dataset?.meta.datasetVersion" :capture="capture" @restore="restore"/>
      <button @click="reset">重置表格</button>
    </div>
    <div v-for="(c,i) in conditions" :key="i" class="explore-tools">
      <span>{{ i ? "且" : "筛选" }}</span>
      <select v-model="c.key" :aria-label="'筛选指标'+(i+1)">
        <option v-for="m in measures" :key="m.key" :value="m.key">{{ m.label }} ({{ m.unit }})</option>
      </select>
      <select v-model="c.op" :aria-label="'比较方式'+(i+1)">
        <option value="gt">大于</option><option value="gte">大于等于</option>
        <option value="lt">小于</option><option value="lte">小于等于</option><option value="eq">等于</option>
      </select>
      <input v-model.number="c.value" type="number" step="any" placeholder="输入数值" :aria-label="'筛选值'+(i+1)" />
      <button :aria-label="'移除条件'+(i+1)" @click="conditions.splice(i,1)"><X :size="14"/></button>
    </div>
    <details v-if="mode==='明细'" class="column-options">
      <summary><SlidersHorizontal :size="14"/> 显示列 · {{ shown.length }} 项指标</summary>
      <label v-for="m in measures" :key="m.key"><input v-model="visible" type="checkbox" :value="m.key"
        :disabled="visible.length===1 && visible[0]===m.key" /> {{m.label}}</label>
    </details>
    <div class="explore-tools summary-tools">
      <span>{{ rows.length }} 条匹配记录 · 已选 {{ chosen.length }} 条</span>
      <button v-if="selected.length" @click="selected=[]">取消所选</button>
      <select v-model="metric" aria-label="分析指标">
        <option v-for="m in measures" :key="m.key" :value="m.key">{{ m.label }} ({{ m.unit }})</option>
      </select>
      <span v-if="summary.length">最小 {{ display(summary[0],metric) }} · 均值 {{ fmt(summary[1],3) }} · 最大 {{ display(summary[2],metric) }}</span>
      <button :disabled="!analysis.length" @click="emit('export',analysis)"><Download :size="14"/>{{ chosen.length?'导出选中数据':'导出筛选数据' }}</button>
    </div>
    <p class="hint">拖动指标表头换序，拖动右边线调宽。统计、透视、图表及本表导出使用{{ chosen.length ? "勾选记录" : "全部匹配记录" }}。均值按城市年度等权计算。金额为元/人，比值为倍，消费率为 %。</p>
    <p v-if="!rows.length" class="empty-state">没有匹配记录，请调整搜索或筛选条件。</p>
    <template v-else-if="mode==='明细'">
      <p class="hint">按住 Shift 点击列名可多列排序。点击城市可查看来源或联动首页。</p>
      <div class="table-scroll">
        <table class="data-table">
          <thead><tr>
            <th><input type="checkbox" aria-label="全选匹配记录" :checked="all" :indeterminate="!!chosen.length && !all" @change="selected=all?[]:rows.map(rowId)" /></th>
            <th v-for="(f,i) in fields" :key="f.key" :draggable="i>1"
              :style="i>1?{position:'relative',minWidth:(widths[f.key]||156)+'px',width:(widths[f.key]||156)+'px'}:{}"
              @dragstart="dragKey=f.key" @dragend="dragKey=''" @dragover.prevent @drop.prevent="reorder(f.key)">
              <span v-if="i>1" class="col-grip" role="separator" tabindex="0" aria-orientation="vertical"
                :aria-label="f.label+'列宽'" :aria-valuenow="widths[f.key]||156" aria-valuemin="116" aria-valuemax="480"
                draggable="true" @dragstart.stop.prevent @pointerdown.stop.prevent="begin"
                @pointermove="($event.currentTarget as HTMLElement).hasPointerCapture($event.pointerId)&&resize(f.key,origin+$event.clientX)"
                @keydown.left.prevent="resize(f.key,(widths[f.key]||156)-12)" @keydown.right.prevent="resize(f.key,(widths[f.key]||156)+12)"/>
              <button @click="table.getColumn(f.key)?.toggleSorting(undefined,$event.shiftKey)">{{f.label}} <span>{{sortMark(f.key)}}</span></button>
            </th>
          </tr></thead>
          <TransitionGroup tag="tbody" name="record" :css="ui.motionEnabled">
            <template v-for="r in paged" :key="rowId(r)">
              <tr :class="{chosen:selected.includes(rowId(r))}">
                <td><input v-model="selected" type="checkbox" :value="rowId(r)" :aria-label="'选择'+r.city+r.year" /></td>
                <td><button class="city-detail" :aria-expanded="expanded===rowId(r)" @click="expanded=expanded===rowId(r)?'':rowId(r)">
                  <span class="city-dot" :style="{background:colors[r.city]}"></span>{{r.city}} {{expanded===rowId(r)?'−':'+'}}</button></td>
                <td>{{r.year}}</td>
                <td v-for="m in shown" :key="m.key" :style="bar(r[m.key],m.key)">{{display(r[m.key],m.key)}}</td>
              </tr>
              <tr v-if="expanded===rowId(r)"><td :colspan="fields.length+1">
                <div class="row-evidence">
                  <button @click="focus(r)">仅在首页查看 {{r.city}} {{r.year}}</button>
                  <template v-for="s in store.dataset?.sources.filter(s=>r.sourceIds.includes(s.id))" :key="s.id">
                    <a v-if="sourceUrl(s.url)" :href="sourceUrl(s.url)" target="_blank" rel="noopener noreferrer">{{s.title}} · {{s.table}}</a>
                  </template>
                </div>
              </td></tr>
            </template>
          </TransitionGroup>
        </table>
      </div>
      <div class="explore-tools">
        <select v-model.number="size" aria-label="每页条数"><option v-for="n in [12,24,50]" :key="n" :value="n">每页 {{n}} 条</option></select>
        <span>第 {{ page }} / {{ pages }} 页</span>
        <button :disabled="page===1" aria-label="上一页" @click="page--"><ChevronLeft :size="16"/></button>
        <button :disabled="page>=pages" aria-label="下一页" @click="page++"><ChevronRight :size="16"/></button>
      </div>
    </template>
    <template v-else-if="mode==='透视'">
      <div class="explore-tools">
        <button :aria-pressed="transpose" @click="transpose=!transpose">交换行列</button>
        <label><input type="checkbox" v-model="multi"/> 对比全部显示指标</label>
        <span>行均值仅统计非空观测。点击数值联动首页。</span>
      </div>
      <div class="table-scroll"><table class="data-table pivot">
        <thead><tr><th>{{transpose?'年份':'城市'}}</th><th>指标</th><th v-for="d in dimensions" :key="d">{{d}}</th><th>行均值</th></tr></thead>
        <tbody><tr v-for="r in grid" :key="r.group+'-'+r.m.key"><td>{{r.group}}</td><td>{{r.m.label}} · {{r.m.unit}}</td>
          <td v-for="c in r.cells" :key="c.city+c.year" :style="c.value===null?{}:bar(c.value,r.m.key)">
            <button v-if="c.value!==null" @click="store.focusPoint(c.city,c.year);router.push('/overview')">{{display(c.value,r.m.key)}}</button>
            <span v-else>—</span>
          </td><td>{{display(r.mean,r.m.key)}}</td>
        </tr></tbody>
      </table></div>
    </template>
    <template v-else>
      <details class="chart-builder">
        <summary>自由制图 · 拖动或点击字段</summary>
        <div class="explore-tools">
          <button v-for="dim in (['year','city'] as const)" :key="dim" draggable="true"
            @dragstart="$event.dataTransfer?.setData('text/plain',dim)" @click="axis=dim">{{dim==='year'?'年份':'城市'}}</button>
        </div>
        <div class="explore-tools">
          <button v-for="m in measures" :key="m.key" draggable="true" :aria-pressed="metric===m.key"
            @dragstart="$event.dataTransfer?.setData('text/plain',m.key)" @click="metric=m.key">{{m.label}}</button>
        </div>
        <div class="explore-tools">
          <span @dragover.prevent @drop.prevent="dropAxis">横轴 · {{axis==='year'?'年份':'城市'}}</span>
          <span @dragover.prevent @drop.prevent="dropMetric">纵轴 · {{current.label}}</span>
          {{axis==='year'?'按城市分组':'按年份分组 · 柱状图'}}
        </div>
      </details>
      <ChartCard :key="axis" :title="current.label" :subtitle="analysis.length+' 条城市年度记录 · '+current.unit">
      <ChartView :option="chart" :label="current.label+' · 表格分析'" :unit="current.unit"
        :context="pivot.map(r=>r.city).join('、')+' · 仅分析表内 '+analysis.length+' 条记录，空白不补零'" />
    </ChartCard>
    </template>
  </section>
</template>

<style scoped>
.col-grip{position:absolute;right:0;top:12%;height:76%;width:8px;border-right:2px solid #9ab6c5;cursor:col-resize;touch-action:none}
.col-grip:hover,.col-grip:focus{background:#369abb55}
</style>
