<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ArrowRight, BookmarkPlus, ChartNoAxesColumnIncreasing, ChevronLeft, ChevronRight, Database, ExternalLink, LoaderCircle, X } from "lucide-vue-next";
import { api } from "../api";
import { appendBrief, chartPreview, pointValue, sourceUrl } from "../pointDetails";
import { useDataStore } from "../store";
import { useUiStore } from "../ui";
type Fact = {key:string; region:string; year:number; population:string; value:number; unit:string; indicator:string; frequency:string; statistic:string; source_url:string; source_locator:string; verification:string; dataset_version:string};
const ui=useUiStore(), store=useDataStore(), route=useRoute(), router=useRouter();
const dialog = ref<HTMLDialogElement>();
const selection = computed(() => ui.pointSelection);
const point = computed(() => selection.value?.point);
const preview = computed(() => chartPreview(selection.value?.preview));
const index = computed(() => selection.value?.options.findIndex(item => item.key === point.value?.key) ?? -1);
const leaving = ref(false);
let closeTimer: ReturnType<typeof setTimeout> | undefined;
const rows = ref<Fact[]>([]);
const boundaryCount = ref<number>();
const loading = ref(false), error = ref("");
const supported = computed(() => !!(point.value?.metric && point.value.city && point.value.year && point.value.population && point.value.year >= (store.dataset?.meta.startYear ?? 2020) && point.value.year <= 2025 && point.value.version));
const exact = computed(() => {
  const p = point.value;
  return p?.values.length === 1 && typeof p.values[0] === "number" ?
    rows.value.find(row => row.region === (p.region ?? p.city) && row.dataset_version === p.version &&
      row.unit === p.unit && Math.abs(row.value - Number(p.values[0])) < 0.000001) : undefined;
});
const districts = computed(() => rows.value.filter(row => row.region !== point.value?.city && row.dataset_version === point.value?.version)
  .sort((a,b)=>b.value-a.value));
const count = computed(()=>new Set(districts.value.map(row=>row.region)).size);
const geoCodes:Record<string,string> = {北京:"110000",上海:"310000",天津:"120000",重庆:"500000"};
function close() {
  if (leaving.value || !ui.pointSelection) return;
  if (!ui.motionEnabled) { ui.pointSelection = null; return; }
  leaving.value = true;
  closeTimer = setTimeout(() => { ui.pointSelection = null; }, 180);
}
onBeforeUnmount(() => clearTimeout(closeTimer));
function choose(key:string) {
  if (!selection.value) return;
  const selected = selection.value.options.find(item=>item.key===key);
  if (selected) selection.value.point = selected;
}
function step(offset: number) {
  const next = selection.value?.options[index.value + offset];
  if (next) choose(next.key);
}
watch(selection, (value) => {
  clearTimeout(closeTimer);
  leaving.value = false;
  if (value && !dialog.value?.open) dialog.value?.showModal();
  else if (!value && dialog.value?.open) dialog.value.close();
});
watch(point,async (p,_,cleanup) => {
  const controller = new AbortController();
  cleanup(()=>controller.abort());
  rows.value=[]; boundaryCount.value=undefined; error.value=""; loading.value=false;
  if (!p || !supported.value) return;
  const query = new URLSearchParams({city:p.city!,start:String(p.year),end:String(p.year),population:p.population!,
     indicator:p.metric!,scope:"core",page_size:"200"});
  loading.value=true;
  try {
    const response=await api<{items:Fact[];total:number}>("/api/observations?"+query,{signal:controller.signal});
    if (controller.signal.aborted) return;
    rows.value=response.items.filter(row=>row.indicator===p.metric && row.frequency==="annual" && row.statistic==="level");
    if (response.total <= 200 && geoCodes[p.city!]) {
      const boundary=await api<{features:{properties:{name:string}}[]}>("/geo/"+geoCodes[p.city!]+".json",{signal:controller.signal}).catch(()=>null);
      if (boundary && !controller.signal.aborted) {
        const names=new Set(boundary.features.map(item=>item.properties.name));
        if (districts.value.every(row=>names.has(row.region))) boundaryCount.value=names.size;
      }
    }
  } catch (cause) { if (!controller.signal.aborted) error.value=(cause as Error).message; }
  finally { if (!controller.signal.aborted) loading.value=false; }
});
function focus() {
  const p=point.value;
  if (!p?.city || !store.dataset?.meta.cities.includes(p.city)) return;
  store.focusPoint(p.city,p.year);
  close();
  if (!["/overview","/income","/consumption","/gap","/correlation","/evaluation"].includes(route.path)) void router.push("/overview");
}
function save() {
  const p=point.value;
  if (!p) return;
  const url=sourceUrl(exact.value?.source_url);
  const issue = appendBrief({point:p,preview:selection.value?.preview,annotations:selection.value?.annotations,
    source:url ? {url,locator:exact.value?.source_locator ?? ""} : undefined});
  if (issue) ui.notify(issue, "error");
  else ui.notify("已加入研究简报");
}
</script>
<template>
  <dialog ref="dialog" class="point-drawer glass" :class="{leaving}" aria-labelledby="point-title" @cancel.prevent="close" @click.self="close">
    <article v-if="point">
      <header class="research-dialog-head"><span class="research-feature-icon"><ChartNoAxesColumnIncreasing :size="21" /></span>
        <div><p>数据点详情</p><h2 id="point-title">{{point.title}}</h2></div>
        <button class="icon-button" type="button" aria-label="关闭数据详情" @click="close"><X :size="19"/></button>
      </header>
      <div class="point-picker">
        <label class="point-choice">选择数据点 <select :value="point.key" @change="choose(($event.target as HTMLSelectElement).value)">
          <option v-for="item in selection?.options" :key="item.key" :value="item.key">{{item.label}}</option>
        </select></label>
        <div class="point-stepper">
          <button class="icon-button" type="button" aria-label="上一个数据点" :disabled="index <= 0" @click="step(-1)"><ChevronLeft :size="16"/></button>
          <span v-if="index >= 0">{{index + 1}} / {{selection?.options.length}}</span>
          <button class="icon-button" type="button" aria-label="下一个数据点" :disabled="index >= (selection?.options.length ?? 0) - 1" @click="step(1)"><ChevronRight :size="16"/></button>
        </div>
      </div>
      <div class="point-value-slot"><Transition name="research-reveal">
        <div :key="point.key" class="point-value"><span>{{ point.label }}</span><strong>{{ pointValue(point) }} <small v-if="point.unit">{{ point.unit }}</small></strong></div>
      </Transition></div>
      <dl class="point-meta"><div><dt>筛选与口径</dt><dd>{{point.context}}</dd></div>
        <div v-if="point.version"><dt>当前发布版本</dt><dd>{{point.version}}</dd></div>
      </dl>
      <section class="point-evidence"><h3><Database :size="17" /> 记录与来源</h3>
        <p v-if="loading" role="status"><LoaderCircle :size="14" class="busy-spin" /> 正在核对已发布记录…</p>
        <p v-else-if="error" role="alert">{{error}}</p>
        <template v-else-if="exact"><p>{{exact.region}} · {{exact.year}} 年 · {{exact.population}} · {{exact.indicator}}</p>
          <p>{{exact.source_locator}}<span v-if="exact.verification"> · {{exact.verification}}</span></p>
          <a v-if="sourceUrl(exact.source_url)" :href="sourceUrl(exact.source_url)" class="text-link" target="_blank" rel="noopener noreferrer">查看官方原件 <ExternalLink :size="13" /></a>
        </template>
        <p v-else-if="supported">当前发布版本中未核对到同口径、同数值的单条原始记录。</p>
        <p v-else>这里展示图上的数据。派生指标、模型结果或缺少明确统计维度的点，须结合图表口径阅读。</p>
      </section>
      <section v-if="supported && !loading && !error" class="point-evidence">
        <h3>同年同口径区县记录</h3>
        <p v-if="boundaryCount != null">{{count}} / {{boundaryCount}} 个区县有已发布记录，缺测 {{boundaryCount-count}} 个。</p>
        <p v-else>{{count}} 个区县有已发布记录。</p>
        <div v-if="districts.length" class="point-table"><table>
          <thead><tr><th scope="col">区县</th><th scope="col">数值</th><th scope="col">来源</th></tr></thead>
          <tbody><tr v-for="row in districts" :key="row.key"><td>{{row.region}}</td><td>{{row.value.toLocaleString('zh-CN')}} {{row.unit}}</td>
            <td><a v-if="sourceUrl(row.source_url)" class="text-link" :href="sourceUrl(row.source_url)" target="_blank" rel="noopener noreferrer">官方原件</a></td>
          </tr></tbody>
        </table></div>
      </section>
      <figure v-if="preview" class="point-preview">
        <figcaption>当前图表快照</figcaption><img :src="preview" :alt="point.title + '的图表快照'" />
      </figure>
      <footer>
        <button v-if="point.city && store.dataset?.meta.cities.includes(point.city)" class="button subtle" type="button" @click="focus">应用为看板筛选</button>
        <button class="button primary" type="button" @click="save" :disabled="loading"><BookmarkPlus :size="16" /> 加入研究简报</button>
        <RouterLink to="/brief" class="text-link" @click="close">查看简报 <ArrowRight :size="13" /></RouterLink>
      </footer>
    </article>
  </dialog>
</template>

