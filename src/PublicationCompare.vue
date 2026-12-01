<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { ArrowRight, GitCompareArrows, LoaderCircle, RefreshCw, Search } from "lucide-vue-next";
import { api } from "./api";
import { sourceUrl } from "./pointDetails";

type Version = {id: string; current: boolean; publishedAt: string; facts: number | null};
type Kind = "added" | "removed" | "revised";
type Fact = {city: string; region: string; period: string; frequency: string; population: string;
  indicator: string; statistic: string; scope: string; value: number; unit: string; source_url: string;
  source_locator: string; verification: string};
type Comparison = {summary: Record<Kind, number>; total: number; beforeFacts: number; afterFacts: number;
  items: {key: string; kind: Kind; changed: string[]; before: Fact | null; after: Fact | null}[]};

const labels = {added: "新增", revised: "修订", removed: "移出"} satisfies Record<Kind, string>;
const changes: Record<string,string> = {value:"数值", scope:"入库范围", source_url:"来源链接",
  source_locator:"原文位置", source_sha256:"原件内容", verification:"核验状态"};
const terms: Record<string,string> = {core:"核心事实", auxiliary:"辅助指标", annual:"年度", quarterly:"季度",
  monthly:"月度", level:"观测值", growth:"增速", ratio:"比值", share:"占比"};
const term = (value?: string) => value ? terms[value] ?? value : "";
const categories = ["added", "revised", "removed"] as const;
const versions = ref<Version[]>([]);
const before = ref(""), after = ref(""), filter = ref<Kind | "">("");
const draft = ref(""), search = ref(""), page = ref(1), selected = ref("");
const result = ref<Comparison>();
const refreshKey = ref(0), loadingVersions = ref(false), loading = ref(false);
const versionError = ref(""), compareError = ref("");
const format = new Intl.NumberFormat("zh-CN", {maximumFractionDigits: 8});
const pages = computed(() => Math.max(1, Math.ceil((result.value?.total ?? 0) / 20)));
const versionName = (item: Version) =>
  (item.current ? "当前发布 · " : "") + new Date(item.publishedAt).toLocaleDateString("zh-CN") + " · " + item.id.slice(0, 8);

watch(refreshKey, async (_, __, cleanup) => {
  const controller = new AbortController();
  cleanup(() => controller.abort());
  loadingVersions.value = true;
  versionError.value = "";
  try {
    const entries = await api<Version[]>("/api/publications", {signal: controller.signal});
    versions.value = entries;
    if (!entries.some(item => item.id === after.value)) after.value = entries[0]?.id ?? "";
    if (!entries.some(item => item.id === before.value && item.id !== after.value))
      before.value = entries.find(item => item.id !== after.value)?.id ?? "";
  } catch (error) {
    if (!controller.signal.aborted) versionError.value = (error as Error).message;
  } finally {
    if (!controller.signal.aborted) loadingVersions.value = false;
  }
}, {immediate: true});

watch([before, after, filter, search], () => { page.value = 1; selected.value = ""; }, {flush: "sync"});
watch([before, after, filter, search, page, refreshKey], async (_, __, cleanup) => {
  const controller = new AbortController();
  cleanup(() => controller.abort());
  compareError.value = "";
  result.value = undefined;
  selected.value = "";
  loading.value = false;
  if (!before.value || !after.value || before.value === after.value) return;
  const query = new URLSearchParams({before: before.value, after: after.value, search: search.value, page: String(page.value)});
  if (filter.value) query.set("kind", filter.value);
  loading.value = true;
  try { result.value = await api<Comparison>("/api/publications/compare?" + query, {signal: controller.signal}); }
  catch (error) { if (!controller.signal.aborted) compareError.value = (error as Error).message; }
  finally { if (!controller.signal.aborted) loading.value = false; }
});
</script>

<template>
  <section class="glass publication-panel" aria-labelledby="publication-heading">
    <header class="publication-header">
      <span class="research-feature-icon"><GitCompareArrows :size="22" /></span>
      <div><h2 id="publication-heading">发布版本对比</h2><p>核对两次正式发布的数值、来源和入库范围。</p></div>
      <button type="button" class="button subtle" :disabled="loadingVersions || loading" @click="refreshKey++"><RefreshCw :size="15" /> 更新版本</button>
    </header>
    <p v-if="versionError" class="publication-state" role="alert">{{versionError}}</p>
    <p v-else-if="loadingVersions && !versions.length" class="publication-state" role="status">正在读取发布历史…</p>
    <div v-else-if="versions.length < 2" class="publication-state">
      <h3>{{versions.length ? "目前只有一个可用版本" : "暂无可用的发布版本"}}</h3>
      <p v-if="versions[0]">{{versionName(versions[0])}}<span v-if="versions[0].facts !== null"> · {{format.format(versions[0].facts)}} 条事实</span></p>
      <p>下一次成功发布后，即可比较新增、修订与移出的记录。</p>
    </div>
    <template v-else>
      <div class="publication-selectors">
        <label>基准版本<select v-model="before" aria-label="基准版本"><option v-for="item in versions" :key="item.id" :value="item.id" :disabled="item.id === after">{{versionName(item)}}</option></select></label>
        <ArrowRight :size="19" aria-hidden="true" />
        <label>对比版本<select v-model="after" aria-label="对比版本"><option v-for="item in versions" :key="item.id" :value="item.id" :disabled="item.id === before">{{versionName(item)}}</option></select></label>
      </div>
      <form class="publication-search" @submit.prevent="search = draft.trim()">
        <label class="search-box"><Search :size="16" /><input v-model="draft" maxlength="100" aria-label="搜索变更记录" placeholder="搜索区县、期间或指标" /></label>
        <button class="button subtle" type="submit">筛选</button>
        <button v-if="search" class="button subtle" type="button" @click="draft = search = ''">清除</button>
      </form>
      <div class="publication-counts" aria-label="变更类别">
        <button type="button" :aria-pressed="!filter" @click="filter = ''"><span>全部变更</span><strong>{{result ? Object.values(result.summary).reduce((sum, value) => sum + value, 0) : '—'}}</strong></button>
        <button v-for="item in categories" :key="item" type="button" :class="item" :aria-pressed="filter === item" @click="filter = item"><span>{{labels[item]}}记录</span><strong>{{result?.summary[item] ?? '—'}}</strong></button>
      </div>
      <p v-if="loading" class="publication-state" role="status"><LoaderCircle class="busy-spin" :size="16" /> 正在核对两个版本…</p>
      <p v-else-if="compareError" class="publication-state" role="alert">{{compareError}}</p>
      <template v-else-if="result">
        <p class="publication-totals">基准 {{format.format(result.beforeFacts)}} 条事实 · 对比 {{format.format(result.afterFacts)}} 条事实 · 当前 {{format.format(result.total)}} 条变更</p>
        <p v-if="!result.items.length" class="publication-state">当前条件下没有变更记录。</p>
        <ul v-else class="publication-list">
          <li v-for="item in result.items" :key="item.key">
            <button class="publication-row" type="button" :aria-expanded="selected === item.key" @click="selected = selected === item.key ? '' : item.key">
              <span class="publication-kind" :class="item.kind">{{labels[item.kind]}}</span>
              <span><strong>{{(item.after ?? item.before)?.region}} · {{(item.after ?? item.before)?.indicator}}</strong><small>{{(item.after ?? item.before)?.period}} · {{(item.after ?? item.before)?.population}} · {{term((item.after ?? item.before)?.statistic)}}</small></span>
              <span class="publication-values">{{item.before ? format.format(item.before.value) : '—'}} → {{item.after ? format.format(item.after.value) : '—'}} {{(item.after ?? item.before)?.unit}}</span>
            </button>
            <Transition name="research-reveal">
              <div v-if="selected === item.key" class="publication-sources">
                <p v-if="item.changed.length">修订内容 {{item.changed.map(field => changes[field]).join('、')}}</p>
                <dl v-for="side in [{label:'基准版本', fact:item.before},{label:'对比版本', fact:item.after}]" :key="side.label">
                  <dt>{{side.label}}</dt>
                  <dd v-if="side.fact"><strong>{{format.format(side.fact.value)}} {{side.fact.unit}}</strong><span>{{side.fact.verification}} · {{term(side.fact.scope)}} · {{term(side.fact.frequency)}}</span>
                    <span v-if="side.fact.source_locator">{{side.fact.source_locator}}</span>
                    <a v-if="sourceUrl(side.fact.source_url)" class="text-link" :href="sourceUrl(side.fact.source_url)" target="_blank" rel="noopener noreferrer">查看官方原件</a>
                  </dd><dd v-else>该版本无此记录</dd>
                </dl>
              </div>
            </Transition>
          </li>
        </ul>
        <div v-if="pages > 1" class="publication-pages">
          <button type="button" class="button subtle" :disabled="page <= 1" @click="page--">上一页</button><span>第 {{page}} / {{pages}} 页</span><button type="button" class="button subtle" :disabled="page >= pages" @click="page++">下一页</button>
        </div>
      </template>
    </template>
  </section>
</template>
