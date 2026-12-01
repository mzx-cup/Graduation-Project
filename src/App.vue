<script setup lang="ts">
import { nextTick, computed, onMounted, onBeforeUnmount } from "vue";
import { useRoute } from "vue-router";
import { useDataStore } from "./store";
import { useUiStore } from "./ui";
import AppearanceSettings from "./components/AppearanceSettings.vue";
import ToastStack from "./components/ToastStack.vue";
import PointDrawer from "./components/PointDrawer.vue";
import LocalChat from "./components/LocalChat.vue";
import LiquidRefraction from "./components/LiquidRefraction.vue";
import {
  LayoutDashboard,
  ChartNoAxesCombined,
  ShoppingBag,
  ArrowLeftRight,
  Waypoints,
  Hexagon,
  Table2,
  BookOpen,
  ArrowUpRight,
  Sun,
  Moon,
  ChevronRight,
  CircleHelp,
  Layers3,
  PanelLeftClose,
  PanelLeftOpen,
  SlidersHorizontal,
  Workflow,
  Network,
  Map,
} from "lucide-vue-next";
import { ref } from "vue";
const store = useDataStore(),
  ui = useUiStore(),
  route = useRoute(),
  collapsed = ref(false);
const sidebar = ref<HTMLElement | null>(null);
const nav = [
  {
    path: "overview",
    label: "数据概览",
    en: "Overview",
    icon: LayoutDashboard,
  },
  {
    path: "income",
    label: "收入分析",
    en: "Income",
    icon: ChartNoAxesCombined,
  },
  {
    path: "consumption",
    label: "消费分析",
    en: "Consumption",
    icon: ShoppingBag,
  },
  {
    path: "gap",
    label: "城乡差距",
    en: "Urban–rural gap",
    icon: ArrowLeftRight,
  },
  {
    path: "correlation",
    label: "相关性分析",
    en: "Correlation",
    icon: Waypoints,
  },
  { path: "evaluation", label: "综合评价", en: "Evaluation", icon: Hexagon },
  {path:'mining',label:'挖掘分析',en:'Data mining',icon:Network},
];
const current = computed(
  () =>
    [
      ...nav,
      { path: "data", label: "数据与来源" },
      { path: "methods", label: "研究方法" },
      {path:'pipeline',label:'数据工程'},
      {path:'brief',label:'研究简报'},
      {path:'district-map',label:'区县地图'},
    ].find((n) => route.path === `/${n.path}`)?.label ?? "数据概览",
);
// Keep pointer lighting on a small composited layer; read layout only on entry/scroll.
let reflectionFrame = 0;
let reflectedPanel: HTMLElement | null = null;
let bounds: DOMRect | null = null;
let pointerX = 0, pointerY = 0, lastReflection = 0;
function clearReflection() {
  bounds = null;
  reflectedPanel = null;
  cancelAnimationFrame(reflectionFrame);
  reflectionFrame = 0;
}
let themeChanging = false;
async function toggleTheme(event: MouseEvent) {
  if (themeChanging) return;
  if (!ui.motionEnabled || !document.startViewTransition) {
    store.dark = !store.dark;
    return;
  }
  const rect = (event.currentTarget as HTMLElement).getBoundingClientRect();
  const x = event.detail ? event.clientX : rect.left + rect.width / 2;
  const y = event.detail ? event.clientY : rect.top + rect.height / 2;
  const radius = Math.hypot(Math.max(x, innerWidth-x), Math.max(y, innerHeight-y));
  themeChanging = true;
  const root = document.documentElement;
  root.classList.add("theme-ripple");
  try {
    const transition = document.startViewTransition(async () => {
      store.dark = !store.dark;
      await nextTick();
    });
    await transition.ready;
    root.animate({clipPath:["circle(0px at "+x+"px "+y+"px)","circle("+radius+"px at "+x+"px "+y+"px)"]},
      {duration:590,easing:"cubic-bezier(.23,.68,.29,1)",pseudoElement:"::view-transition-new(root)"});
    await transition.finished;
  } catch {
    // The document may become hidden during the transition.
  } finally {
    themeChanging = false;
    root.classList.remove("theme-ripple");
  }
}
function reflect(event: PointerEvent) {
  if (!ui.motionEnabled || ui.glass === "quiet" || event.pointerType === "touch") return;
  const panel = (event.target as HTMLElement).closest<HTMLElement>(".chart-card, .filter-bar");
  if (!panel) return;
  if (reflectedPanel !== panel || !bounds) {
    reflectedPanel = panel;
    bounds = panel.getBoundingClientRect();
  }
  pointerX = event.clientX - bounds.left;
  pointerY = event.clientY - bounds.top;
  if (reflectionFrame || event.timeStamp - lastReflection < 32) return;
  lastReflection = event.timeStamp;
  reflectionFrame = requestAnimationFrame(() => {
    reflectionFrame = 0;
    panel.style.setProperty("--mx", `${pointerX}px`);
    panel.style.setProperty("--my", `${pointerY}px`);
  });
}
onMounted(() => {
  window.addEventListener("scroll", clearReflection, { capture: true, passive: true });
  window.addEventListener("resize", clearReflection, { passive: true });
});
onBeforeUnmount(() => {
  clearReflection();
  window.removeEventListener("scroll", clearReflection, true);
  window.removeEventListener("resize", clearReflection);
});
onMounted(store.load);
</script>
<template>
  <div
    class="app-shell"
    :class="{ 'sidebar-collapsed': collapsed }"
    @pointermove="reflect"
  >
    <div class="ambient-scene" aria-hidden="true">
      <span></span><span></span><span></span>
    </div>
    <LiquidRefraction v-if="sidebar && ui.glass === 'liquid' && ui.motionEnabled" :surface="sidebar" />
    <aside ref="sidebar" class="sidebar glass liquid-navigation">
      <div id="sidebar-navigation" class="sidebar-scroll">
      <RouterLink to="/overview" class="brand" aria-label="城乡之间首页"
        ><div class="brand-mark"><span></span><span></span><span></span></div>
        <div class="brand-text">
          <strong>城乡之间<span class="brand-dot">.</span></strong
          ><small>URBAN · RURAL OBSERVATORY</small>
        </div></RouterLink
      >
      <div class="side-label">研究工作台 <span>WORKSPACE</span></div>
      <nav aria-label="主要导航">
        <RouterLink
          v-for="n in nav"
          :key="n.path"
          :to="`/${n.path}`"
          class="nav-link"
          :title="n.label"
          ><component :is="n.icon" :size="18" :stroke-width="1.7" /><span>{{
            n.label
          }}</span
          ><ChevronRight class="nav-chevron" :size="13"
        /></RouterLink>
      </nav>
      <div class="side-divider"></div>
      <div class="side-label">研究支持 <span>RESOURCES</span></div>
      <nav aria-label="研究支持">
        <RouterLink to="/district-map" class="nav-link" title="区县地图"><Map :size="18" :stroke-width="1.7"/><span>区县地图</span></RouterLink>
        <RouterLink to="/pipeline" class="nav-link" title="数据工程"><Workflow :size="18" :stroke-width="1.7"/><span>数据工程</span></RouterLink>
        <RouterLink to="/data" class="nav-link" title="数据与来源"
          ><Table2 :size="18" :stroke-width="1.7" /><span
            >数据与来源</span
          ></RouterLink
        ><RouterLink to="/methods" class="nav-link" title="研究方法"
          ><BookOpen :size="18" :stroke-width="1.7" /><span
            >研究方法</span
          ></RouterLink
        >
      </nav>
      <div class="sidebar-bottom">
        <div class="side-art">
          <div class="orb orb-one"></div>
          <div class="orb orb-two"></div>
          <div class="cube-wrap">
            <div class="cube-layer layer-back"></div>
            <div class="cube-layer layer-middle"></div>
            <div class="cube-layer layer-front"></div>
            <Layers3 :size="54" :stroke-width="0.7" />
          </div>
          <span class="art-label">BETWEEN CITIES, BEYOND NUMBERS</span
          ><strong>读懂差异，看见发展。</strong>
          <p>以数据，描绘城乡生活的变迁</p>
          <RouterLink to="/methods"
            >探索研究框架 <ArrowUpRight :size="13"
          /></RouterLink>
        </div>
      </div>
      </div>
      <div class="side-footer">
          <span class="side-footer-label"><span class="status-dot"></span> 四大直辖市 · 数据观测</span>
          <button
            class="icon-button"
            :aria-label="collapsed ? '展开侧栏' : '收起侧栏'"
            :aria-expanded="!collapsed"
            aria-controls="sidebar-navigation"
            @click="collapsed = !collapsed"
          >
            <PanelLeftOpen v-if="collapsed" :size="15" /><PanelLeftClose
              v-else
              :size="15"
            />
          </button>
      </div>
    </aside>
    <div class="main-shell">
      <header class="topbar">
        <div class="breadcrumb">
          <span>研究工作台</span><ChevronRight :size="13" /><strong>{{
            current
          }}</strong>
        </div>
        <div class="topbar-right">
          <button
            class="icon-button appearance-button"
            aria-label="显示与动效设置"
            title="显示与动效设置"
            @click="ui.settingsOpen = true"
          >
            <SlidersHorizontal :size="17" />
          </button>
          <span class="update-time"
            ><span class="status-dot"></span>数据核验
            {{ store.dataset?.meta.updated ?? "2026-11-25" }}</span
          ><span class="top-separator"></span
          ><button
            class="icon-button theme-toggle"
            :aria-label="store.dark ? '切换浅色主题' : '切换深色主题'"
            @click="toggleTheme"
          >
            <Sun v-if="!store.dark" :size="18" /><Moon
              v-else
              :size="18"
            /></button
          ><RouterLink
            class="icon-button"
            to="/methods"
            aria-label="查看方法说明"
            ><CircleHelp :size="18" /></RouterLink
          ><span class="avatar" title="毕业设计 · 研究工作台">研</span>
        </div>
      </header>
      <main v-if="store.loading && !['/pipeline', '/district-map', '/brief'].includes(route.path)" class="loading-state">
        <div class="loading-orb"></div>
        <h2>正在整理城乡数据</h2>
        <p>让每一个数字都有据可循</p>
      </main>
      <main v-else-if="store.error && !['/pipeline', '/district-map', '/brief'].includes(route.path)" class="loading-state">
        <h2>暂时无法加载数据</h2>
        <p>{{ store.error }}</p>
        <button class="button primary" @click="store.load">重新加载</button>
      </main>
      <RouterView v-else v-slot="{ Component }"
        ><Transition name="page" mode="out-in"
          ><component :is="Component" :key="route.path" /></Transition
      ></RouterView>
    </div>
    <AppearanceSettings />
    <ToastStack />
    <LocalChat />
    <PointDrawer />
  </div>
</template>
