<script setup lang="ts">
import {wantsChart} from "../domain/chatIntent";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { Cpu, ArrowUp, BrainCircuit, Check, Palette, LoaderCircle, RotateCcw, Sparkles, Square, X } from "lucide-vue-next";
import EnginePanel from "./EnginePanel.vue";
import ChatCompanion from "./ChatCompanion.vue";
import { useRouter } from "vue-router";
import { measures, matches, planConditions, type ChartPlan } from "../domain/explorer";
import { api } from "../api";
import { useUiStore } from "../ui";
import { useDataStore } from "../store";
import { appendBrief, type ChartQuestion } from "../pointDetails";

type Table = { title: string; columns: string[]; rows: (string | number | null)[][] };
type Message = { role: "user" | "assistant"; content: string; incomplete?: boolean; method?: "data" | "model"; thinking?: boolean; elapsed?: number; processOpen?: boolean; scope?: string; tables?: Table[]; model?: string; savedToBrief?: boolean };
type Source = { id: string; filename: string };
type ChatEvent =
  | { type: "meta"; scope: string; model: string; method: "data" | "model"; thinking: boolean }
  | { type: "status"; phase: "thinking" | "fallback" }
  | { type: "evidence"; tables: Table[] }
  | { type: "delta"; text: string }
  | { type: "error"; message: string }
  | { type: "reset" }
  | { type: "done"; tokensPerSecond?:number|null };

const router = useRouter();
const store = useDataStore();
const ui = useUiStore();
let previousMessages: Message[] | null = null;
const chart = ref<ChartQuestion | null>(null);
const seconds = ref(0);
const open = ref(false);
const choosing = ref(false);
const looks = [
  {key: "robot", name: "小蓝"},
  {key: "cat", name: "桃桃猫"},
  {key: "sprout", name: "芽芽"},
] as const;
const messages = ref<Message[]>([]);
const sources = ref<Source[]>([]);
const source = ref("");
const model = ref("");
const thinkingModel = ref<string | null>(null);
const deep = ref(false), light=ref(false),normalName=ref(""),lightName=ref("");
const engine=ref<InstanceType<typeof EnginePanel>>();
const rate=ref<number>();
const profile=computed(()=>deep.value?"deep":light.value?"light":"normal");
const nextModel=computed(()=>deep.value?thinkingModel.value:light.value?lightName.value:normalName.value);
function chooseModel(mode:"normal"|"light"|"deep",name:string){
 if(busy.value)return;
 deep.value=mode==="deep";light.value=mode==="light";
 if(light.value)lightName.value=name;
 model.value=name;
}
const scope = ref("");
const question = ref("");
const busy = ref(false);
const error = ref("");
const retryText=ref(""), fallback=ref(false);
const sourceError = ref("");
const floating = computed(() => ui.floating && !ui.presenting);
const launcher = ref<HTMLButtonElement>();
const input = ref<HTMLTextAreaElement>();
const log = ref<HTMLElement>();
const lookName = computed(() => looks.find(item => item.key === ui.companion)?.name ?? "小蓝");
type XY = { x:number; y:number };
const positionKey = "urban-rural:companion-position:v1";
function loadPosition(): XY | null {
  try {
    const p=JSON.parse(localStorage.getItem(positionKey) ?? "null");
    return p && Number.isFinite(p.x) && Number.isFinite(p.y) ? p : null;
  } catch { return null; }
}
const savedPosition=ref(loadPosition());
const pixel=ref<XY|null>(null);
const dragging=ref(false);
let gesture: {id:number; origin:XY; press:XY} | null=null;
let suppressClick=false;
const placement=computed(()=>pixel.value ? {left:pixel.value.x+"px", top:pixel.value.y+"px", right:"auto", bottom:"auto"} : undefined);
function bounds() {
  const el=launcher.value;
  const compact=innerWidth<=760;
  return {x:Math.max(8,innerWidth-(el?.offsetWidth??96)-8),
    y:Math.max(8,innerHeight-(el?.offsetHeight??100)-(compact?85:8))};
}
function clamp(value:XY) {
  const b=bounds();
  return {x:Math.max(8,Math.min(b.x,value.x)),y:Math.max(8,Math.min(b.y,value.y))};
}
function restorePosition() {
  if (floating.value && savedPosition.value && launcher.value) {
    const b=bounds();
    pixel.value=clamp({x:savedPosition.value.x*b.x,y:savedPosition.value.y*b.y});
  }
}
watch(() => floating.value, () => nextTick(restorePosition));
function startDrag(event:PointerEvent) {
  if (!event.isPrimary || event.button!==0 || !launcher.value) return;
  const rect=launcher.value.getBoundingClientRect();
  suppressClick=false;
  gesture={id:event.pointerId,origin:{x:rect.left,y:rect.top},press:{x:event.clientX,y:event.clientY}};
  launcher.value.setPointerCapture(event.pointerId);
}
function drag(event:PointerEvent) {
  if (!gesture || gesture.id!==event.pointerId) return;
  const dx=event.clientX-gesture.press.x,dy=event.clientY-gesture.press.y;
  if (!dragging.value && Math.hypot(dx,dy)<7) return;
  dragging.value=true;
  pixel.value=clamp({x:gesture.origin.x+dx,y:gesture.origin.y+dy});
}
function stopDrag(event:PointerEvent) {
  if (!gesture || gesture.id!==event.pointerId) return;
  const tap = !dragging.value && event.type === "pointerup" && event.pointerType === "touch";
  if (dragging.value && pixel.value) {
    suppressClick=true;
    const b=bounds();
    savedPosition.value={x:pixel.value.x/b.x,y:pixel.value.y/b.y};
    try { localStorage.setItem(positionKey,JSON.stringify(savedPosition.value)); } catch { /* Optional preference. */ }
  }
  dragging.value=false;
  gesture=null;
  if (tap) {
    suppressClick=true;
    requestAnimationFrame(() => { if (!open.value) void show(); });
  }
}
function openCompanion(event:MouseEvent) {
  if (suppressClick && event.detail!==0) { suppressClick=false; return; }
  void show();
}
onMounted(() => {
  restorePosition();
  window.addEventListener("resize",restorePosition);
});
let active: AbortController | undefined;
let follow = true;

function close() {
  open.value = false;
  void nextTick(() => { restorePosition(); launcher.value?.focus(); });
}

async function show() {
  open.value = true;
  sourceError.value = "";
  await nextTick();
  input.value?.focus();
  scrollToLatest();
  const [info, uploads] = await Promise.allSettled([
    api<{ model: string; thinkingModel: string | null }>("/api/chat"),
    api<Source[]>("/api/uploads"),
  ]);
  if (info.status === "fulfilled") {
    normalName.value=info.value.model;
    if(!busy.value)model.value = info.value.model;
    thinkingModel.value = info.value.thinkingModel;
  }
  if (uploads.status === "fulfilled") {
    sources.value = uploads.value;
    if (source.value && !sources.value.some((item) => item.id === source.value)) {
      source.value = "";
      clear();
    }
  } else {
    sourceError.value = "暂时无法读取上传数据列表。";
  }
}

const plan = ref<ChartPlan|null>(null);
const previous=ref<ChartPlan|null>(null);
watch(()=>store.dataset?.meta.datasetVersion,()=>{previous.value=null;plan.value=null});
const planning = ref(false);
const planInfo = computed(()=>{
  const p=plan.value, dataset=store.dataset;
  if(!p || !dataset) return null;
  const measure=measures.find(m=>m.key===p.metric);
  if(!measure) return null;
  const conditions=planConditions(p);
  const count=dataset.records.filter(r=>p.cities.includes(r.city)&&r.year>=p.start&&r.year<=p.end&&matches(r,"",conditions)).length;
  const symbols = {gt:">",lt:"<",gte:"≥",lte:"≤",eq:"="};
  return {count,label: measure.label + (p.operator ? " "+symbols[p.operator]+p.threshold : "")+" ("+measure.unit+")"};
});
watch([question,source,chart],()=>{ plan.value=null; });
async function previewPlan() {
  if(planning.value || busy.value || !store.dataset) return;
  const text=question.value.trim();
  if(!text) { question.value="重庆和北京 2020 到 2025 年农村收入折线图"; return; }
  planning.value=true; error.value=""; plan.value=null;
  try {
    const result=await api<ChartPlan>("/api/chat/plan",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({question:text,previous:previous.value,cities:store.selected,start:store.start,end:store.end})});
    if(result.start<store.dataset.meta.startYear || result.end>store.dataset.meta.endYear)
      throw Error("问题中的年份在当前发布范围以外。");
    if(question.value.trim()===text && !source.value && !chart.value) plan.value=result;
  } catch(e) { error.value=e instanceof Error?e.message:"图表请求失败"; }
  finally { planning.value=false; }
}
async function applyPlan() {
  if(!plan.value || !planInfo.value?.count) return;
  previous.value=plan.value;
  store.chartPlan=plan.value;
  plan.value=null;question.value="";close();
  await router.push({path:"/data",query:{tab:"records"}});

}
function clear() {
  retryText.value="";fallback.value=false;
  previous.value=null;
  plan.value=null;
  messages.value = [];
  question.value = "";
  scope.value = "";
  error.value = "";
  follow = true;
}

function exitChart() {
  chart.value = null;
  clear();
  messages.value = previousMessages ?? [];
  previousMessages = null;
}
async function copyAnswer(content: string) {
  try {
    await navigator.clipboard.writeText(content);
    ui.notify("已复制回复");
  } catch {
    ui.notify("当前浏览器无法访问剪贴板", "error");
  }
}
function saveAnalysis(reply: Message) {
  const current = chart.value;
  if (!current || busy.value || reply.incomplete || reply.savedToBrief || !reply.content.trim()) return;
  const issue = appendBrief({
    preview: current.preview,
    annotations: current.annotations,
    analysis: {title: current.title, context: current.context, origin: current.origin,
      content: reply.content.trim(), model: reply.model},
  });
  if (issue) ui.notify(issue, "error");
  else { reply.savedToBrief = true; ui.notify("图表和 AI 解读已加入研究简报"); }
}

function updateFollow() {
  if (log.value) follow = log.value.scrollHeight - log.value.scrollTop - log.value.clientHeight < 60;
}

function scrollToLatest() {
  if (follow && log.value) log.value.scrollTop = log.value.scrollHeight;
}

function onKey(event: KeyboardEvent) {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing && event.keyCode !== 229) {
    event.preventDefault();
    void send();
  }
}

function retry(){
 if(busy.value || !retryText.value)return;
 if(messages.value.at(-1)?.incomplete)messages.value.pop();
 if(messages.value.at(-1)?.role==="user" && messages.value.at(-1)?.content===retryText.value)messages.value.pop();
 void send(retryText.value);
}
async function send(suggestion?: string) {
  const content = (suggestion ?? question.value).trim();
  if (!content || busy.value || planning.value) return;
  if (!source.value && !chart.value && !suggestion && wantsChart(content,!!previous.value)) {
    await previewPlan(); return;
  }
  retryText.value="";fallback.value=false;
  const controller = new AbortController();
  active = controller;
  busy.value = true;
  ui.chartAnalysisTitle = chart.value?.title ?? "";
  const started = performance.now();
  seconds.value = 0;
  const timer = setInterval(() => { seconds.value = Math.floor((performance.now() - started) / 1000); }, 250);
  error.value = "";
  question.value = "";
  follow = true;
  messages.value.push({ role: "user", content });
  const history = messages.value
    .filter((item) => item.content && !item.incomplete)
    .slice(-9)
    .map(({ role, content }) => ({ role, content: content.slice(0, 2000) }));
  messages.value.push({ role: "assistant", content: "" });
  const reply = messages.value[messages.value.length - 1]!;
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      signal: controller.signal,
      headers: { "Content-Type": "application/json", Accept: "application/x-ndjson" },
      body: JSON.stringify({
        messages: history,
        cities: store.selected,
        start: store.start,
        end: store.end,
        upload_id: chart.value ? null : source.value || null,
        deep: deep.value,
        lightweight:light.value,
        chart: chart.value?.evidence ?? null,
      }),
    });
    if (!response.ok || !response.body) {
      const responseError = await response.json().catch(() => null);
      throw new Error(typeof responseError?.detail === "string" ? responseError.detail : `问答服务暂不可用（${response.status}）`);
    }
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = "";
    let finished = false;
    try {
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += value;
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";
        for (const line of lines) {
          if (!line.trim()) continue;
          const item: ChatEvent = JSON.parse(line);
          if (item.type === "meta") {
            model.value = item.model;
            scope.value = item.scope;
            reply.scope = item.scope;
            reply.method = item.method;
            reply.model = item.model;
            reply.thinking = item.thinking;
          } else if (item.type === "status") {
            fallback.value=item.phase==="fallback";
            reply.thinking=!fallback.value;
          }
          else if (item.type === "delta") {
            if (reply.thinking && reply.elapsed === undefined) {
              reply.elapsed = Math.round((performance.now() - started) / 1000);
              reply.processOpen = false;
            }
            reply.content += item.text;
          }
          else if (item.type === "evidence") reply.tables = item.tables;
          else if (item.type === "reset") { reply.content = ""; reply.elapsed = undefined; reply.processOpen = true; }
          else if (item.type === "error") throw new Error(item.message);
          else if (item.type === "done") {
            finished = true;
            if(item.tokensPerSecond)rate.value=item.tokensPerSecond;
          }
        }
      }
      if (!finished || !reply.content) throw new Error("回复未完成，请重试。");
    } finally {
      await reader.cancel().catch(() => undefined);
      reader.releaseLock();
    }
  } catch (cause) {
    reply.incomplete = true;
    if (controller.signal.aborted) {
      if (!reply.content && !reply.tables?.length) messages.value = messages.value.filter((item) => item !== reply);
      error.value = "已停止生成。";
    } else {
      if (!reply.content && !reply.tables?.length) messages.value = messages.value.filter((item) => item !== reply);
      error.value = (cause as Error).message;
      if(!reply.content)retryText.value=content;
    }
  } finally {
    clearInterval(timer);
    if (reply.thinking && reply.elapsed === undefined) reply.elapsed = seconds.value;
    active = undefined;
    busy.value = false;
    ui.chartAnalysisTitle = "";
  }
}

watch(() => ui.chartQuestion, async (item) => {
  if (!item) return;
  ui.chartQuestion = null;
  if (busy.value) { ui.notify("请先等待或停止当前问答", "info"); return; }
  if (!chart.value) previousMessages = messages.value.slice();
  clear();
  chart.value = item;
  await show();
  await send(item.title.includes("跨图分析")?"请对照仪表盘中的多个指标，引用城市、年份和数值，区分名次与原值。指出一致和分歧，避免因果推断。":"请解读这张图表：它表达什么、最值得关注的对比或趋势是什么、读图时要注意什么？");
});
watch(() => messages.value.at(-1)?.content, () => nextTick(scrollToLatest), { flush: "post" });
onBeforeUnmount(() => { active?.abort(); ui.chartAnalysisTitle = ""; window.removeEventListener("resize",restorePosition); });
</script>

<template>
  <Teleport to="body" :disabled="!floating">
    <button
      v-if="!open"
      ref="launcher"
      type="button"
      :class="[floating ? 'companion-launcher' : 'assistant-button', { dragging }]"
      :aria-label="'与' + lookName + '聊天'"
      :style="floating ? placement : undefined"
      @pointerdown="floating && startDrag($event)" @pointermove="drag" @pointerup="stopDrag"
      @pointercancel="stopDrag" @lostpointercapture="stopDrag" @click="openCompanion"
    ><ChatCompanion :appearance="ui.companion" :active="busy" /><span class="companion-caption">{{ floating ? lookName : "AI" }}</span></button>
  </Teleport>
  <Teleport to="body">
    <EnginePanel ref="engine" :profile="profile" :busy="busy" :rate="rate" @choose="chooseModel"/>
    <Transition name="chat-panel">
      <section v-if="open" class="local-chat glass" aria-labelledby="local-chat-title" @keydown.esc.stop="close">
        <header class="chat-heading">
          <span class="chat-avatar"><ChatCompanion :appearance="ui.companion" :active="busy" /></span>
          <div><h2 id="local-chat-title">{{lookName}}</h2><p>本地 · {{busy?model:(nextModel||model||"助手")}}</p></div>
          <button type="button" class="icon-button" aria-label="本地 AI 引擎" title="检测连接、切换模型" @click="engine?.open()"><Cpu :size="17"/></button>
          <button type="button" class="icon-button" aria-label="更换伙伴外形" title="更换伙伴外形" :aria-expanded="choosing" aria-controls="chat-companion-picker" @click="choosing = !choosing"><Palette :size="17" /></button>
          <button type="button" class="icon-button" aria-label="清空聊天" title="清空聊天" :disabled="busy || !messages.length" @click="clear"><RotateCcw :size="16" /></button>
          <button type="button" class="icon-button" aria-label="关闭数据问答" title="关闭" @click="close"><X :size="18" /></button>
        </header>
        <div class="chat-context">
          <fieldset v-if="choosing" id="chat-companion-picker" class="chat-companion-picker">
            <legend>伙伴外形</legend>
            <div class="chat-companion-options">
              <label v-for="look in looks" :key="look.key">
                <input v-model="ui.companion" type="radio" name="chat-companion" :value="look.key" />
                <ChatCompanion :appearance="look.key" />
                <span class="chat-companion-name">{{ look.name }}</span>
              </label>
            </div>
          </fieldset>
          <div class="chat-controls"><div v-if="chart" class="chat-chart-source"><Sparkles :size="17" class="chat-chart-spark" /><span>{{ chart.title }}</span> <button type="button" class="button subtle" :disabled="busy" @click="exitChart">退出图表解读</button></div>
          <label v-else>数据来源
            <select v-model="source" :disabled="busy" @change="clear">
              <option value="">正式研究数据</option>
              <option v-for="item in sources" :key="item.id" :value="item.id">{{ item.filename }}</option>
            </select>
          </label>
          <label class="chat-thinking">
            <input v-model="deep" @change="light=false" type="checkbox" :disabled="busy" />
            <BrainCircuit :size="15" /> 深度分析<span v-if="deep"> · 耗时较长</span>
          </label>
          </div>
          <small v-if="deep && !thinkingModel">当前使用普通模型，仍会提供已核算的分析依据。</small>
          <small v-if="scope">{{ scope }}</small>
          <small v-else-if="!source && !chart">{{ store.selected.join("、") }} · {{ store.start }}—{{ store.end }}</small>
          <small v-if="sourceError" role="status">{{ sourceError }}</small>
        </div>
        <div ref="log" class="chat-log" role="log" aria-label="问答记录" aria-live="off" @scroll.passive="updateFollow">
          <div v-if="!messages.length" class="chat-suggestions">
            <ChatCompanion :appearance="ui.companion" />
            <h3>今天想了解什么？</h3>
            <p>可以问收支指标、区县数据或 2026 年预测。</p>
            <template v-if="!source">
              <button type="button" @click="send('熵权法如何计算综合得分？')">熵权法如何计算综合得分？</button>
              <button type="button" @click="send('上海 2025 年农村居民可支配收入是多少？')">上海 2025 年农村收入是多少？</button>
              <button type="button" @click="send('分析四市 2020 到 2025 年农村居民可支配收入的变化，并比较 2025 年排名。')">分析四市农村收入趋势与排名</button>
            </template>
            <button v-else type="button" @click="send('这个数据集包含哪些指标和年份？')">有哪些指标和年份？</button>
          </div>
          <div v-for="(item, index) in messages" :key="index" class="chat-message" :class="[item.role, {'chart-chat-message':chart}]">
            <span class="chat-role">{{ item.role === "user" ? "你" : item.method === "data" ? "助手 · 数据核对" : item.thinking ? "助手 · 深度分析" : "助手" }}</span>
            <div v-if="chart && item.role === 'assistant'" class="chart-ai-phase" :class="{pending: busy && index === messages.length - 1}">
              <LoaderCircle v-if="busy && index === messages.length - 1" class="busy-spin" :size="15" />
              <Check v-else-if="!item.incomplete" :size="15" />
              <span>{{busy && index === messages.length - 1 ? (item.content ? "正在输出解读" : "正在读取图表并组织解读") : (item.incomplete ? "解读未完成" : "图表解读已完成")}}</span>
              <i v-if="busy && index === messages.length - 1" aria-hidden="true"></i>
            </div>
            <details v-if="item.thinking" class="chat-process" :open="item.elapsed === undefined || item.processOpen"
              @toggle="item.elapsed !== undefined && (item.processOpen = ($event.target as HTMLDetailsElement).open)">
              <summary>{{ item.elapsed === undefined ? "分析中 · " + seconds + " 秒" : "已分析 " + item.elapsed + " 秒" }}</summary>
              <ol><li>{{ item.scope ? "读取 " + item.scope : "确认筛选范围和指标口径" }}</li><li>{{ item.tables?.length ? "核算比较、变化与可用记录" : "核对当前资料与数据边界" }}</li><li>组织结论并说明限制</li></ol>
            </details>
            <p v-if="item.content" :class="{'chart-ai-streaming': chart && item.role === 'assistant' && busy && index === messages.length - 1}">{{ item.content }}</p>
            <p v-else-if="!item.incomplete"><LoaderCircle class="chat-spinner" :size="15" /> {{ item.thinking ? "正在思考并核对数据…" : "正在准备回复…" }}</p>
            <div v-if="item.role === 'assistant' && item.content && !(busy && index === messages.length - 1)" class="chat-answer-actions">
              <button type="button" class="chat-copy" @click="copyAnswer(item.content)">复制回复</button>
              <button v-if="chart && !item.incomplete" type="button" class="chat-copy" :disabled="busy || item.savedToBrief" @click="saveAnalysis(item)">
                {{ item.savedToBrief ? "已加入研究简报" : "加入研究简报" }}
              </button>
              <RouterLink v-if="item.savedToBrief" class="text-link" to="/brief" @click="close">查看简报</RouterLink>
            </div>
            <details v-if="item.tables?.length" class="chat-evidence">
              <summary>查看已核算数据</summary>
              <div v-for="table in item.tables" :key="table.title" class="chat-evidence-table">
                <table>
                  <caption>{{ table.title }}</caption>
                  <thead><tr><th v-for="column in table.columns" :key="column" scope="col">{{ column }}</th></tr></thead>
                  <tbody><tr v-for="(row, index) in table.rows" :key="index"><td v-for="(cell, col) in row" :key="col">{{ cell ?? "—" }}</td></tr></tbody>
                </table>
              </div>
            </details>
          </div>
        </div>
        <form class="chat-form" @submit.prevent="send()">
          <div v-if="!source && !chart && store.dataset" class="plan-tools">
            <button v-if="previous" type="button" :disabled="planning" @click="previous=null;plan=null">沿用{{measures.find(m=>m.key===previous?.metric)?.label}} · 点此取消</button>
            <button type="button" :disabled="busy||planning" @click="previewPlan">
              {{ planning ? "识别中…" : question.trim() ? "预览图表" : "试试一句话画图" }}
            </button>
            <template v-if="plan && planInfo">
              <span>{{plan.method}}识别 · {{plan.cities.join("、")}} · {{plan.start}}—{{plan.end}} ·
                {{planInfo.label}} · {{plan.kind==="line"?"折线图":"柱状图"}} · {{planInfo.count}} 条匹配 {{plan.operator?({eq:"=",gt:">",gte:">=",lt:"<",lte:"<="}[plan.operator]+String(plan.threshold)):""}}</span>
              <button type="button" :disabled="!planInfo.count" @click="applyPlan">应用到数据表</button>
            </template>
          </div>
          <p v-if="error" class="chat-error" role="status">{{ error }} <button v-if="retryText && !busy" type="button" class="text-link" @click="retry">重试本轮</button></p>
          <p v-else-if="fallback && busy" class="chat-error" role="status">首轮未返回正文，已切换到本机普通模式继续回答。</p>
          <div class="chat-input-row">
            <textarea ref="input" v-model="question" rows="2" maxlength="2000" aria-label="数据问题" placeholder="输入你的数据问题…" @keydown="onKey"></textarea>
            <button v-if="busy" type="button" class="chat-send" aria-label="停止生成" @click="active?.abort()"><Square :size="16" /></button>
            <button v-else type="submit" class="chat-send" aria-label="发送问题" :disabled="!question.trim()"><ArrowUp :size="19" /></button>
          </div>
        </form>
      </section>
    </Transition>
  </Teleport>
</template>
