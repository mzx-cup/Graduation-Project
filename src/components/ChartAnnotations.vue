<script setup lang="ts">
import { computed, nextTick, ref } from "vue";
import { Flag, Pencil, Plus, Trash2, X } from "lucide-vue-next";
import { annotationKinds, readAnnotations, writeAnnotations, type ChartAnnotation } from "../chartAnnotations";
import { sourceUrl, type PointTrace } from "../pointDetails";
import { useUiStore } from "../ui";

const props = defineProps<{metric: PointTrace["metric"]; years: number[]; cities: string[]; items: ChartAnnotation[]}>();
const ui = useUiStore();
const dialog = ref<HTMLDialogElement>();
const titleInput = ref<HTMLInputElement>();
const editing = ref("");
const activeYear = ref<number>();
const error = ref("");
const form = ref<Pick<ChartAnnotation, "title" | "detail" | "url" | "year" | "kind" | "city">>();
const displayed = computed(() => activeYear.value === undefined ? props.items : props.items.filter(item => item.year === activeYear.value));

function open(year?: number) {
  activeYear.value = year;
  editing.value = "";
  form.value = undefined;
  error.value = "";
  if (!dialog.value?.open) dialog.value?.showModal();
}
function edit(item?: ChartAnnotation) {
  editing.value = item?.id ?? "";
  form.value = item ? {...item} : {title:"", detail:"", url:"", city:"", kind:"背景事件", year:activeYear.value ?? props.years.at(-1)!};
  error.value = "";
  void nextTick(() => titleInput.value?.focus());
}
function save() {
  if (!form.value) return;
  const fields = form.value;
  const title = fields.title.trim(), url = fields.url.trim();
  if (!title || !props.years.includes(fields.year)) { error.value = "请填写标题并选择当前图表中的年份。"; return; }
  if (url && (!sourceUrl(url) || !URL.canParse(url))) { error.value = "来源链接须为有效的 HTTP 或 HTTPS 地址。"; return; }
  const current = readAnnotations();
  if (!editing.value && current.length >= 100) { error.value = "标注已达到 100 条，请先整理已有标注。"; return; }
  const item: ChartAnnotation = {...fields, id: editing.value || crypto.randomUUID(), metric: props.metric,
    title, detail: fields.detail.trim(), url};
  const updated = editing.value ? current.map(entry => entry.id === item.id ? item : entry) : [...current, item];
  if (!writeAnnotations(updated)) { error.value = "当前浏览器无法保存标注。"; return; }
  activeYear.value = undefined;
  form.value = undefined;
  ui.notify("趋势标注已保存");
}
function remove(id: string) {
  if (writeAnnotations(readAnnotations().filter(item => item.id !== id))) ui.notify("已移除趋势标注");
  else error.value = "当前浏览器无法更新标注。";
}
defineExpose({open});
</script>

<template>
  <Teleport to="body">
    <dialog ref="dialog" class="glass annotations-dialog" aria-label="趋势事件标注" @click.self="dialog?.close()">
      <article>
        <header class="research-dialog-head">
          <span class="research-feature-icon"><Flag :size="21" /></span>
          <div><h2>趋势事件标注</h2><p>{{metric}} · 标注保存在当前浏览器</p></div>
          <button type="button" class="icon-button" aria-label="关闭趋势标注" @click="dialog?.close()"><X :size="19" /></button>
        </header>
        <div v-if="!form" class="annotation-list">
          <div class="annotation-controls">
            <button v-if="activeYear !== undefined" type="button" class="button subtle" @click="activeYear = undefined">查看所有年份</button>
            <button type="button" class="button primary" @click="edit()"><Plus :size="16" /> 新建标注</button>
          </div>
          <p v-if="!displayed.length" class="publication-state">当前筛选内暂无标注。可记录口径调整、异常波动或可核查的背景事件。</p>
          <div v-for="item in displayed" :key="item.id" class="annotation-item">
            <div><small>{{item.year}} 年 · {{item.city || '全部城市'}} · {{item.kind}}</small><h3>{{item.title}}</h3>
              <p v-if="item.detail">{{item.detail}}</p>
              <a v-if="sourceUrl(item.url)" :href="sourceUrl(item.url)" class="text-link" target="_blank" rel="noopener noreferrer">查看事件来源</a>
            </div>
            <button type="button" class="icon-button" :aria-label="'编辑 ' + item.title" @click="edit(item)"><Pencil :size="15" /></button>
            <button type="button" class="icon-button" :aria-label="'移除 ' + item.title" @click="remove(item.id)"><Trash2 :size="15" /></button>
          </div>
        </div>
        <form v-else class="annotation-form" @submit.prevent="save">
          <div class="annotation-fields">
            <label>年份<select v-model.number="form.year"><option v-for="yr in years" :key="yr" :value="yr">{{yr}} 年</option></select></label>
            <label>城市<select v-model="form.city"><option value="">全部城市</option><option v-for="city in cities" :key="city">{{city}}</option></select></label>
            <label>标注类型<select v-model="form.kind"><option v-for="kind in annotationKinds" :key="kind">{{kind}}</option></select></label>
          </div>
          <label>标题<input ref="titleInput" v-model="form.title" maxlength="60" required placeholder="例如，统计口径调整" /></label>
          <label>说明<textarea v-model="form.detail" maxlength="450" rows="3" placeholder="记录变更内容、适用范围或待核对之处"></textarea></label>
          <label>来源链接（可选）<input v-model="form.url" maxlength="350" placeholder="https://…" /></label>
          <div class="annotation-controls"><button type="button" class="button subtle" @click="form = undefined; error = ''">返回标注列表</button><button class="button primary" type="submit">保存标注</button></div>
        </form>
        <p v-if="error" class="publication-state" role="alert">{{error}}</p>
      </article>
    </dialog>
  </Teleport>
</template>
