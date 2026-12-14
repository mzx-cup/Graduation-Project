<script setup lang="ts">
import { ref, computed } from "vue";
import { useQuery, useMutation } from "@tanstack/vue-query";
import type { components } from "./generated/api";
type Results = components["schemas"]["Results"];
const input = ref(""),
  term = ref("");
async function request(
  q: string,
  ask = false,
  signal?: AbortSignal,
): Promise<Results> {
  const res = await fetch(
    ask ? "/api/library/ask" : "/api/library/search?q=" + encodeURIComponent(q),
    ask
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: q }),
        }
      : { signal },
  );
  const body = await res.json();
  if (!res.ok)
    throw Error(
      typeof body.detail === "string" ? body.detail : "资料库请求失败",
    );
  return body;
}
const search = useQuery({
  queryKey: ["library", term],
  queryFn: ({ queryKey, signal }) => request(queryKey[1], false, signal),
  retry: false,
  staleTime: 60000,
});
const ai = useMutation({ mutationFn: (q: string) => request(q, true) });
const results = computed(() => ai.data.value ?? search.data.value);
const failure = computed(() => ai.error.value ?? search.error.value);
const busy = computed(() => ai.isPending.value || search.isFetching.value);
function submit(ask = false) {
  if (busy.value) return;
  ai.reset();
  term.value = input.value.trim();
  if (ask) ai.mutate(term.value);
  else if (search.isError.value) void search.refetch();
}
</script>
<template>
  <main class="workspace board">
    <section class="page-intro">
      <div>
        <div class="eyebrow">RESEARCH LIBRARY</div>
        <h1>文献检索</h1>
        <p>
          在本地 PDF
          中查找统计口径和原始材料。点击编号对应的原页，核对表头、单位与脚注。
        </p>
      </div>
    </section>
    <section class="glass experiment">
      <form class="board-actions" @submit.prevent="submit()">
        <input
          v-model="input"
          type="search"
          maxlength="100"
          placeholder="输入至少三个连续文字，如农村居民人均可支配收入"
          aria-label="资料关键词"
        />
        <button class="button primary" :disabled="busy">检索原文</button>
        <button
          type="button"
          class="button subtle"
          :disabled="busy || input.trim().length < 3"
          @click="submit(true)"
        >
          小蓝据文回答
        </button>
      </form>
      <div class="board-actions">
        <button
          class="text-link"
          v-for="t in [
            '农村居民人均可支配收入',
            '城镇居民消费支出',
            '居民消费价格指数',
          ]"
          :key="t"
          :disabled="busy"
          @click="
            input = t;
            submit();
          "
        >
          {{ t }}
        </button>
      </div>
      <p v-if="results">
        已去重 {{ results.documents }} 份 · 可检索 {{ results.indexed }} /
        {{ results.pages }} 页 ·
        {{ results.pages - results.indexed }} 页文本不足，未收录。页码按 PDF
        文件顺序。
      </p>
      <p role="status" v-if="busy">
        {{ ai.isPending.value ? "小蓝正在核对摘录…" : "正在检索…" }}
      </p>
      <p role="alert" v-if="failure">{{ failure.message }}</p>
    </section>
    <template v-if="results && term"
      ><h2>“{{ term }}” · 最相关的 {{ results.matches.length }} 页</h2>
      <section v-if="results.answer" class="glass experiment">
        <h3>小蓝解读 · 请复核引文</h3>
        <p class="answer">{{ results.answer }}</p>
      </section>
      <p v-if="!results.matches.length">没有匹配页，请尝试缩短关键词。</p>
      <article
        class="glass experiment"
        v-for="(p, i) in results.matches"
        :key="p.doc + p.page"
      >
        <a
          class="text-link"
          :href="'/api/library/pdf/' + p.doc + '#page=' + p.page"
          target="_blank"
          rel="noopener"
          >[{{ i + 1 }}] {{ p.title }} · {{ p.doc.slice(0, 8) }} · 第
          {{ p.page }} 页 ↗</a
        >
        <p>{{ p.snippet }}</p>
      </article></template
    >
  </main>
</template>
<style scoped>
input {
  flex: 1;
  min-width: 180px;
  padding: 12px;
  border-radius: 12px;
  border: 1px solid #89a6bf88;
  background: transparent;
  color: inherit;
}
article p,
.answer {
  overflow-wrap: anywhere;
  line-height: 1.9;
  white-space: pre-wrap;
}
.board-actions {
  margin: 12px 0;
  justify-content: flex-start;
}
</style>
