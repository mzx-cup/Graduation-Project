<script setup lang="ts">
import {
  Maximize2,
  Minimize2,
  ImageDown,
  RotateCcw,
  LoaderCircle,
} from "lucide-vue-next";
import { nextTick, onBeforeUnmount, provide, ref, shallowRef } from "vue";
import {play} from "../motion";
import { chartActionsKey } from "./chartActions";
import type { ChartActions } from "./chartActions";
import { useUiStore } from "../ui";
const props = defineProps<{ title: string; subtitle?: string; tag?: string }>();
const ui = useUiStore(),
  expanded = ref(false),
  busy = ref(false),
  root = ref<HTMLElement>(),
  panel = ref<HTMLElement>();
const actions = shallowRef<ChartActions | null>(null);
provide(chartActionsKey, actions);
const placeholderHeight = ref(0);
let returnFocus: HTMLElement | null = null,
  previousOverflow: string | undefined,
  previousInert = false;
function unlock() {
  if (previousOverflow === undefined) return;
  document.body.style.overflow = previousOverflow;
  previousOverflow = undefined;
  if (!previousInert) document.querySelector("#app")?.removeAttribute("inert");
}
let flight: Animation|undefined;
let closing=false;
function morph(reverse=false){
 const card=root.value,dialog=panel.value;
 if(!card||!dialog||!ui.motionEnabled)return;
 const start=card.getBoundingClientRect(),end=dialog.getBoundingClientRect();
 if(!start.width||!end.width||!end.height)return;
 const dx=start.left+start.width/2-end.left-end.width/2;
 const dy=start.top+start.height/2-end.top-end.height/2;
 const small={transform:"translate("+dx+"px,"+dy+"px) scale("+start.width/end.width+","+start.height/end.height+")",opacity:.62};
 const full={transform:"none",opacity:1};
 return play(dialog,reverse?[full,small]:[small,full],reverse?195:335);
}
async function toggle() {
  if (expanded.value) {
    close();
    return;
  }
  placeholderHeight.value = root.value!.getBoundingClientRect().height;
  returnFocus = document.activeElement as HTMLElement;
  previousOverflow = document.body.style.overflow;
  previousInert =
    document.querySelector("#app")?.hasAttribute("inert") ?? false;
  expanded.value = true;
  await nextTick();
  if(!panel.value||!expanded.value)return;
  document.body.style.overflow = "hidden";
  document.querySelector("#app")?.setAttribute("inert", "");
  flight=morph();
  panel.value?.querySelector<HTMLElement>("[data-close-chart]")?.focus();
}
async function close() {
  if(!expanded.value||closing)return;
  closing=true;
  flight?.cancel();
  flight=morph(true);
  if(flight)await flight.finished.catch(()=>undefined);
  closing=false;
  if(!root.value)return;
  expanded.value = false;
  unlock();
  nextTick(() => {
    if (returnFocus?.isConnected) returnFocus.focus();
  });
}
function trap(event: KeyboardEvent) {
  if (!expanded.value || event.key !== "Tab") return;
  const items = Array.from(
    panel.value?.querySelectorAll<HTMLElement>(
      'button:not(:disabled),a[href],select,input,[tabindex="0"]',
    ) ?? [],
  );
  const first = items[0],
    last = items.at(-1);
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault();
    last?.focus();
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault();
    first?.focus();
  }
}
async function save() {
  if (!actions.value || busy.value) return;
  busy.value = true;
  try {
    await actions.value.exportPng(props.title);
    ui.notify("图表 PNG 已生成，已交给浏览器下载");
  } catch {
    ui.notify("图表导出失败，请稍后重试", "error");
  } finally {
    busy.value = false;
  }
}
function reset() {
  actions.value?.reset();
  ui.notify("已恢复图例与图表视图，筛选条件保持不变", "info");
}
onBeforeUnmount(()=>{flight?.cancel();unlock()});
</script>
<template>
  <section
    v-reveal ref="root"
    class="glass chart-card"
    :class="{ 'chart-placeholder': expanded }"
    :style="expanded ? { height: `${placeholderHeight}px` } : undefined"
  >
    <Teleport to="body" :disabled="!expanded">
      <div
        v-if="expanded"
        class="chart-backdrop"
        aria-hidden="true"
        @click="close"
      ></div>
      <div
        ref="panel"
        :class="expanded ? 'chart-focus-panel glass' : 'chart-inner'"
        :role="expanded ? 'dialog' : undefined"
        :aria-modal="expanded ? true : undefined"
        :aria-label="expanded ? title : undefined"
        @keydown.esc.stop="close"
        @keydown="trap"
      >
        <header class="card-head">
          <div>
            <h3>
              {{ title }} <span v-if="tag" class="chart-tag">{{ tag }}</span>
            </h3>
            <p v-if="subtitle">{{ subtitle }}</p>
          </div>
          <div class="card-actions">
            <slot name="actions" />
            <div class="chart-tools">
              <button
                v-if="actions"
                class="icon-button chart-tool"
                :aria-label="`恢复${title}视图`"
                title="恢复图例与视图"
                @click="reset"
              >
                <RotateCcw :size="13" />
              </button>
              <button
                v-if="actions"
                class="icon-button chart-tool"
                :aria-label="`导出${title}PNG`"
                title="导出高清 PNG"
                :disabled="busy"
                @click="save"
              >
                <LoaderCircle
                  v-if="busy"
                  class="busy-spin"
                  :size="14"
                /><ImageDown v-else :size="14" />
              </button>
              <button
                class="icon-button expand-button"
                :aria-label="expanded ? '收起图表' : `放大${title}`"
                :title="expanded ? '收起 · Esc' : '放大图表'"
                :aria-expanded="expanded"
                data-close-chart
                @click="toggle"
              >
                <Minimize2 v-if="expanded" :size="14" /><Maximize2
                  v-else
                  :size="14"
                />
              </button>
            </div>
          </div>
        </header>
        <slot />
        <footer v-if="$slots.footer" class="card-foot">
          <slot name="footer" />
        </footer>
        <div v-if="expanded" class="chart-focus-caption">
          <span>可使用图例筛选系列，或导出当前图表</span
          ><span><kbd>Esc</kbd> 返回工作台</span>
        </div>
      </div>
    </Teleport>
  </section>
</template>
