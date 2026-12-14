<script setup lang="ts">
import {
  computed,
  ref,
  onMounted,
  onBeforeUnmount,
  watch,
  nextTick,
} from "vue";
import { useRouter, useRoute } from "vue-router";
import { Search, CornerDownLeft, Check } from "lucide-vue-next";
import { pages } from "../navigation";
const router = useRouter(),
  route = useRoute();
const dialog = ref<HTMLDialogElement>(),
  input = ref<HTMLInputElement>();
const query = ref(""),
  index = ref(0);
const matches = computed(() =>
  pages.filter((p) =>
    (p.label + " " + p.en + " " + p.path)
      .toLowerCase()
      .includes(query.value.trim().toLowerCase()),
  ),
);
watch(query, () => {
  index.value = 0;
  dialog.value?.querySelector("section")?.scrollTo(0, 0);
});
function open() {
  query.value = "";
  index.value = 0;
  dialog.value?.showModal();
  input.value?.focus();
  dialog.value?.querySelector("section")?.scrollTo(0, 0);
}
function hotkey(e: KeyboardEvent) {
  if (
    e.defaultPrevented ||
    e.isComposing ||
    !(e.metaKey || e.ctrlKey) ||
    e.key.toLowerCase() !== "k" ||
    document.querySelector('dialog[open],[aria-modal="true"]')
  )
    return;
  e.preventDefault();
  open();
}
function move(delta: number) {
  const n = matches.value.length;
  if (!n) return;
  index.value = (index.value + n + delta) % n;
  nextTick(() =>
    document
      .getElementById("jump-" + index.value)
      ?.scrollIntoView({ block: "nearest" }),
  );
}
function go(i: number) {
  const page = matches.value[i];
  if (!page) return;
  dialog.value?.close();
  void router.push("/" + page.path);
}
onMounted(() => window.addEventListener("keydown", hotkey));
onBeforeUnmount(() => window.removeEventListener("keydown", hotkey));
</script>
<template>
  <button
    class="jump-trigger"
    title="快速跳转 Ctrl / ⌘ K"
    aria-label="快速跳转"
    @click="open"
  >
    <Search :size="16" /><span>查找页面</span><kbd>Ctrl K</kbd>
  </button>
  <Teleport to="body">
    <dialog
      ref="dialog"
      class="jump-dialog"
      aria-label="快速跳转"
      @click.self="dialog?.close()"
    >
      <header>
        <Search :size="20" /><input
          ref="input"
          v-model="query"
          placeholder="输入页面名称，如收入、地图、简报"
          role="combobox"
          aria-label="搜索页面"
          aria-expanded="true"
          aria-controls="jump-list"
          :aria-activedescendant="matches.length ? 'jump-' + index : undefined"
          @keydown.down.prevent="move(1)"
          @keydown.up.prevent="move(-1)"
          @keydown.enter.prevent="!$event.isComposing && go(index)"
        /><button @click="dialog?.close()">Esc</button>
      </header>
      <section id="jump-list" role="listbox" aria-label="页面">
        <button
          v-for="(p, i) in matches"
          :key="p.path"
          :id="'jump-' + i"
          role="option"
          :aria-selected="index === i"
          tabindex="-1"
          @click="go(i)"
        >
          <component :is="p.icon" :size="18" />{{ p.label
          }}<small>{{ p.en }}</small
          ><Check
            v-if="route.path === '/' + p.path"
            :size="16"
          /><CornerDownLeft v-else-if="index === i" :size="15" />
        </button>
        <p v-if="!matches.length">找不到这个页面，请换个关键词。</p>
      </section>
      <footer>↑ ↓ 选择　 Enter 打开　 Esc 关闭</footer>
    </dialog>
  </Teleport>
</template>
