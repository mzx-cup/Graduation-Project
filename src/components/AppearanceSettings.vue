<script setup lang="ts">
import { ref, watch, nextTick, onBeforeUnmount } from "vue";
import {
  X,
  Sparkles,
  Sun,
  Moon,
  Check,
  Waves,
  Feather,
  Activity,
} from "lucide-vue-next";
import { useUiStore } from "../ui";
const ui = useUiStore(),
  dialog = ref<HTMLDialogElement>();
let previousOverflow: string | undefined;
function unlock() {
  if (previousOverflow !== undefined) {
    document.body.style.overflow = previousOverflow;
    previousOverflow = undefined;
  }
}
watch(
  () => ui.settingsOpen,
  async (open) => {
    await nextTick();
    if (open) {
      previousOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";
      dialog.value?.showModal();
    } else {
      dialog.value?.close();
      unlock();
    }
  },
);
onBeforeUnmount(unlock);
function close() {
  ui.settingsOpen = false;
}
function backdrop(event: MouseEvent) {
  if (event.target !== dialog.value) return;
  const r = dialog.value.getBoundingClientRect();
  if (
    event.clientX < r.left ||
    event.clientX > r.right ||
    event.clientY < r.top ||
    event.clientY > r.bottom
  )
    close();
}
</script>
<template>
  <dialog
    ref="dialog"
    class="appearance-dialog glass"
    aria-labelledby="appearance-title"
    @cancel="close"
    @close="close"
    @click="backdrop"
  >
    <header class="appearance-heading">
      <div class="appearance-icon"><Sparkles :size="21" /></div>
      <div>
        <span class="eyebrow">MAKE IT YOURS</span>
        <h2 id="appearance-title">让界面，合你的心意</h2>
      </div>
      <button class="icon-button" aria-label="关闭显示设置" @click="close">
        <X :size="18" />
      </button>
    </header>
    <div class="preference-section">
      <h3>界面主题</h3>
      <div class="preference-options">
        <button
          :class="{ selected: !ui.dark }"
          :aria-pressed="!ui.dark"
          @click="ui.dark = false"
        >
          <Sun :size="18" /><span
            >晴空浅色<small>清透、轻盈的研究空间</small></span
          ><Check v-if="!ui.dark" :size="15" /></button
        ><button
          :class="{ selected: ui.dark }"
          :aria-pressed="ui.dark"
          @click="ui.dark = true"
        >
          <Moon :size="18" /><span
            >静谧深色<small>适合夜间阅读与展示</small></span
          ><Check v-if="ui.dark" :size="15" />
        </button>
      </div>
    </div>
    <div class="preference-section">
      <h3>玻璃质感</h3>
      <div class="preference-options">
        <button
          :class="{ selected: ui.glass === 'liquid' }"
          :aria-pressed="ui.glass === 'liquid'"
          @click="ui.glass = 'liquid'"
        >
          <Waves :size="18" /><span
            >流光玻璃<small>流动光晕与折射边缘</small></span
          ><Check v-if="ui.glass === 'liquid'" :size="15" /></button
        ><button
          :class="{ selected: ui.glass === 'quiet' }"
          :aria-pressed="ui.glass === 'quiet'"
          @click="ui.glass = 'quiet'"
        >
          <Feather :size="18" /><span
            >柔雾玻璃<small>更克制的背景与反光</small></span
          ><Check v-if="ui.glass === 'quiet'" :size="15" />
        </button>
      </div>
    </div>
    <div class="motion-preference">
      <Activity :size="18" />
      <div>
        <strong>高动效</strong>
        <p>
          {{
            ui.systemReduced
              ? "系统已开启减少动态效果，将优先遵循系统设置。"
              : "启用侧栏弹性过渡、图表入场和流动反光。"
          }}
        </p>
      </div>
      <button
        class="switch"
        role="switch"
        :aria-checked="ui.motion"
        aria-label="高动效"
        @click="ui.motion = !ui.motion"
      >
        <span></span>
      </button>
    </div>
    <div class="motion-speed" v-travel v-if="ui.motionEnabled" role="group" aria-label="动效节奏">
      <span>动效节奏</span>
      <button type="button" :aria-pressed="!ui.quick" @click="ui.quick=false">流畅</button>
      <button type="button" :aria-pressed="ui.quick" @click="ui.quick=true">轻快</button>
    </div>
    <div class="motion-preference">
      <Activity :size="18" />
      <div><strong>紧凑布局</strong><p>缩小卡片间距与表格行高，便于对比更多内容。</p></div>
      <button class="switch" role="switch" aria-label="紧凑布局" :aria-checked="ui.dense" @click="ui.dense=!ui.dense"><span></span></button>
    </div>
    <div class="motion-preference">
      <Activity :size="18" />
      <div><strong>悬浮伙伴</strong><p>开启后可拖动伙伴。关闭时从顶栏打开 AI。</p></div>
      <button class="switch" role="switch" aria-label="悬浮伙伴"
        :aria-checked="ui.floating" @click="ui.floating = !ui.floating"><span></span></button>
    </div>
    <footer class="appearance-footer">
      <span>偏好仅保存在当前浏览器</span
      ><button class="button primary" @click="close">
        完成设置 <Check :size="14" />
      </button>
    </footer>
  </dialog>
</template>
