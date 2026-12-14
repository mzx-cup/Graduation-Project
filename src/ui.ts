import { computed, onScopeDispose, ref, watch } from "vue";
import type { ChartPoint, ChartQuestion } from "./pointDetails";
import type { ChartAnnotation } from "./chartAnnotations";
import {cancelMotion} from "./motion";
import { defineStore } from "pinia";

export type CompanionAppearance = "robot" | "cat" | "sprout";

type Preferences = {
  companion: CompanionAppearance;
  dark: boolean;
  glass: "liquid" | "quiet";
  dense:boolean;
  floating: boolean;
  motion: boolean;
  quick:boolean;
};
const preferenceKey = "urban-rural:appearance:v3";
function readPreferences(): Partial<Preferences> {
  try {
    const current = localStorage.getItem(preferenceKey);
    if (!current) {
      const previous = JSON.parse(localStorage.getItem("urban-rural:appearance:v2") || "{}");
      return { dark: previous?.dark, glass: previous?.glass };
    }
    const value = JSON.parse(current);
    return value && typeof value === "object" ? value : {};
  } catch {
    return {};
  }
}
export const useUiStore = defineStore("ui", () => {
  const saved = readPreferences();
  const dark = ref(saved.dark === true);
  const companion = ref<CompanionAppearance>(saved.companion === "cat" || saved.companion === "sprout" ? saved.companion : "robot");
  const glass = ref<"liquid" | "quiet">(
    saved.glass === "quiet" ? "quiet" : "liquid",
  );
  const dense=ref(saved.dense===true);
  const floating = ref(saved.floating === true);
  const quick=ref(saved.quick===true);
  const motion = ref(saved.motion !== false);
  const settingsOpen = ref(false);
  const pointSelection = ref<{ point: ChartPoint; options: ChartPoint[]; preview?: string; annotations?: ChartAnnotation[] } | null>(null);
  const chartQuestion = ref<ChartQuestion | null>(null);
  const chartAnalysisTitle = ref("");
  const media = window.matchMedia("(prefers-reduced-motion: reduce)");
  const systemReduced = ref(media.matches);
  function updateSystem(event: MediaQueryListEvent) {
    systemReduced.value = event.matches;
  }
  media.addEventListener("change", updateSystem);
  onScopeDispose(() => media.removeEventListener("change", updateSystem));
  const presenting = ref(false);
  const motionEnabled = computed(() => !presenting.value && motion.value && !systemReduced.value);
  watch(
    [dark, glass, dense, quick, motion, systemReduced, companion, floating, presenting],
    () => {
      const root = document.documentElement;
      root.dataset.density=dense.value?"compact":"normal";
      root.dataset.theme = dark.value ? "dark" : "light";
      root.dataset.glass = glass.value;
      root.dataset.pace=quick.value?"quick":"smooth";
      if(!motionEnabled.value)cancelMotion();
      root.dataset.motion = motionEnabled.value ? "on" : "off";
      try {
        localStorage.setItem(
          preferenceKey,
          JSON.stringify({
            dense:dense.value,
            dark: dark.value,
            companion: companion.value,
            floating: floating.value,
            glass: glass.value,
            quick:quick.value,
            motion: motion.value,
          }),
        );
      } catch {
        /* Preferences remain usable without storage. */
      }
    },
    { immediate: true },
  );
  const toasts = ref<
    { id: number; message: string; kind: "success" | "info" | "error" }[]
  >([]);
  let nextId = 0;
  const timers = new Set<ReturnType<typeof setTimeout>>();
  function dismiss(id: number) {
    toasts.value = toasts.value.filter((t) => t.id !== id);
  }
  function notify(
    message: string,
    kind: "success" | "info" | "error" = "success",
  ) {
    const id = ++nextId;
    toasts.value = [...toasts.value.slice(-2), { id, message, kind }];
    const timer = setTimeout(() => {
      dismiss(id);
      timers.delete(timer);
    }, 4300);
    timers.add(timer);
  }
  onScopeDispose(() => timers.forEach(clearTimeout));
  return {
    dark,
    companion,
    dense, floating, quick,
    glass,
    motion,
    settingsOpen,
    chartQuestion,
    chartAnalysisTitle,
    pointSelection,
    systemReduced,
    presenting,
    motionEnabled,
    toasts,
    notify,
    dismiss,
  };
});
