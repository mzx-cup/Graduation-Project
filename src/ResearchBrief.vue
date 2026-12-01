<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from "vue";
import { FileDown, FileText, NotebookPen, Trash2 } from "lucide-vue-next";
import { downloadText } from "./utils";
import { briefAdded, chartPreview, pointValue, readBrief, sourceCatalogUrl, sourceUrl, writeBrief } from "./pointDetails";
import { printBrief } from "./briefPrint";
import { useUiStore } from "./ui";

const ui = useUiStore();
const entries = ref(readBrief());
const report = ref<HTMLElement>();
const printing = ref(false);
const reportDate = ref("");
const items = computed(() => entries.value.map((entry) => {
  const common = {id: entry.id, note: entry.note, preview: chartPreview(entry.preview), annotations: entry.annotations ?? []};
  if ("analysis" in entry) return {
    ...common, title: entry.analysis.title, context: entry.analysis.context,
    content: entry.analysis.content, model: entry.analysis.model,
    source: entry.analysis.origin.label, url: sourceUrl(entry.analysis.origin.url),
    version: entry.analysis.origin.version, value: "", locator: "",
  };
  const point = entry.point;
  return {
    ...common, title: point.title, context: point.context,
    value: [point.label, [pointValue(point), point.unit].filter(Boolean).join(" ")].join(" · "),
    source: entry.source ? "已核对的官方原件" : point.version ? "正式研究数据 · 数据与来源目录" : "图表所示的数据与筛选口径",
    url: sourceUrl(entry.source?.url) ?? (point.version ? sourceCatalogUrl() : undefined),
    locator: entry.source?.locator ?? "", version: point.version, content: "", model: undefined,
  };
}));
const analysisCount = computed(() => items.value.filter(item => item.content).length);

function refresh() { entries.value = readBrief(); }
onMounted(() => window.addEventListener(briefAdded, refresh));
onUnmounted(() => window.removeEventListener(briefAdded, refresh));

function saveNote(id: string, note: string) {
  const current = readBrief();
  const entry = current.find(item => item.id === id);
  if (!entry) return;
  entry.note = note;
  if (writeBrief(current)) refresh();
  else ui.notify("无法保存研究观察，请检查浏览器存储", "error");
}
function remove(id: string) {
  if (writeBrief(readBrief().filter(entry => entry.id !== id))) refresh();
  else ui.notify("无法移除条目，请检查浏览器存储", "error");
}
function downloadMarkdown() {
  const sections = items.value.map(item => [
    "## " + item.title, item.value, "筛选：" + item.context,
    item.preview ? "![图表快照](" + item.preview + ")" : "",
    item.content ? "### AI 分析结论\n\n" + item.content : "",
    item.annotations.length ? "### 趋势事件标注\n\n" + item.annotations.map(annotation =>
      [annotation.year, annotation.city || "全部城市", annotation.kind, annotation.title, annotation.detail, sourceUrl(annotation.url)].filter(Boolean).join(" · ")
    ).join("\n\n") : "",
    item.note ? "### 研究观察\n\n" + item.note : "",
    ["数据来源：" + item.source, item.locator, item.url,
      item.version ? "发布版本：" + item.version : ""].filter(Boolean).join("\n\n"),
  ].filter(Boolean).join("\n\n"));
  downloadText("城乡数据研究简报.md", "# 城乡数据研究简报\n\n" + sections.join("\n\n---\n\n"), "text/markdown;charset=utf-8");
}
async function downloadPdf() {
  if (printing.value) return;
  printing.value = true;
  reportDate.value = new Intl.DateTimeFormat("zh-CN", {dateStyle:"long"}).format(new Date());
  await nextTick();
  try {
    if (report.value) await printBrief(report.value);
  } catch {
    ui.notify("简报打印预览生成失败，请重试", "error");
  } finally { printing.value = false; }
}
</script>

<template>
  <main class="workspace brief-workspace">
    <section class="page-intro brief-intro">
      <div>
        <h1>研究简报</h1>
        <p>整理图表、AI 解读与原始来源，导出可复核的研究记录。</p>
      </div>
      <div class="intro-actions">
        <RouterLink to="/overview" class="button subtle">回到概览</RouterLink>
        <button class="button subtle" :disabled="!items.length" @click="downloadMarkdown"><FileText :size="16" /> 导出 Markdown</button>
        <button class="button primary" :disabled="!items.length || printing" @click="downloadPdf"><FileDown :size="16" /> 导出 PDF</button>
      </div>
    </section>
    <section v-if="!items.length" class="brief-empty glass">
      <NotebookPen :size="28" aria-hidden="true" />
      <h2>简报还没有条目</h2>
      <p>从图表的数据点详情或 AI 回复中选择「加入研究简报」。</p>
    </section>
    <template v-else>
      <div class="brief-summary"><strong>{{items.length}} 条研究记录</strong><span>{{analysisCount}} 条 AI 解读</span><span>保存在此浏览器</span></div>
      <div class="brief-cards">
        <article v-for="item in items" :key="item.id" class="glass brief-card">
          <header>
            <div><p class="brief-kind">{{item.content ? "图表 AI 解读" : "图表数据点"}}</p><h2>{{item.title}}</h2></div>
            <button class="icon-button" type="button" aria-label="移除此条" title="移除此条" @click="remove(item.id)"><Trash2 :size="16" /></button>
          </header>
          <p class="brief-context">{{item.context}}</p>
          <div class="brief-card-body" :class="{'has-preview':item.preview}">
            <img v-if="item.preview" :src="item.preview" :alt="item.title + '的图表快照'" loading="lazy" />
            <div class="brief-findings">
              <p v-if="item.value"><strong>{{item.value}}</strong></p>
              <section v-if="item.content" class="brief-analysis">
                <h3>AI 分析结论</h3>
                <small v-if="item.model">{{item.model}}</small>
                <p>{{item.content}}</p>
              </section>
              <section v-if="item.annotations.length" class="brief-source">
                <h3>趋势事件标注</h3>
                <ul class="brief-annotations"><li v-for="annotation in item.annotations" :key="annotation.id">
                  <strong>{{annotation.year}} · {{annotation.title}}</strong><small>{{annotation.city || '全部城市'}} · {{annotation.kind}}</small>
                  <p v-if="annotation.detail">{{annotation.detail}}</p>
                  <a v-if="sourceUrl(annotation.url)" :href="sourceUrl(annotation.url)" class="text-link" target="_blank" rel="noopener noreferrer">事件来源</a>
                </li></ul>
              </section>
              <section class="brief-source">
                <h3>数据来源</h3>
                <a v-if="item.url" class="text-link" :href="item.url" target="_blank" rel="noopener noreferrer">{{item.source}}</a>
                <p v-else>{{item.source}}</p>
                <p v-if="item.locator">{{item.locator}}</p>
                <small v-if="item.version" :title="item.version">发布版本 {{item.version}}</small>
              </section>
            </div>
          </div>
          <label>研究观察
            <textarea :value="item.note" maxlength="2000" rows="2" placeholder="写下你的观察与核对结果…" @change="saveNote(item.id, ($event.target as HTMLTextAreaElement).value)"></textarea>
          </label>
        </article>
      </div>
    </template>

    <div ref="report" hidden>
      <header class="report-heading">
        <p>城乡之间 · 数据研究</p><h1>城乡数据研究简报</h1>
        <p>{{reportDate}} · {{items.length}} 条研究记录 · {{analysisCount}} 条 AI 解读</p>
      </header>
      <article v-for="(item, index) in items" :key="item.id" class="report-entry">
        <header class="report-entry-header">
          <p class="report-kind">{{index + 1}} / {{items.length}} · {{item.content ? "图表 AI 解读" : "图表数据点"}}</p>
          <h2>{{item.title}}</h2>
          <p class="report-context">{{item.context}}</p>
          <p v-if="item.value" class="report-value"><strong>{{item.value}}</strong></p>
          <figure v-if="item.preview"><img :src="item.preview" :alt="item.title + '的图表快照'" /></figure>
        </header>
        <section v-if="item.content" class="report-analysis">
          <h3>AI 分析结论 <small v-if="item.model">· {{item.model}}</small></h3>
          <p v-for="(paragraph, paragraphIndex) in item.content.split(/\n\s*\n/)" :key="paragraphIndex" class="report-prose">{{paragraph}}</p>
        </section>
        <section v-if="item.note" class="report-note"><h3>研究观察</h3><p class="report-prose">{{item.note}}</p></section>
        <section v-if="item.annotations.length" class="report-note">
          <h3>趋势事件标注</h3>
          <div v-for="annotation in item.annotations" :key="annotation.id" class="report-annotation">
            <p><strong>{{annotation.year}} · {{annotation.title}}</strong> · {{annotation.city || '全部城市'}} · {{annotation.kind}}</p>
            <p v-if="annotation.detail" class="report-prose">{{annotation.detail}}</p>
            <p v-if="sourceUrl(annotation.url)"><a :href="sourceUrl(annotation.url)">{{annotation.url}}</a></p>
          </div>
        </section>
        <footer class="report-source">
          <h3>数据来源</h3>
          <p v-if="item.url"><a :href="item.url">{{item.source}}</a><br />{{item.url}}</p>
          <p v-else>{{item.source}}</p>
          <p v-if="item.locator">{{item.locator}}</p>
          <p v-if="item.version">发布版本 {{item.version}}</p>
        </footer>
      </article>
    </div>
  </main>
</template>
