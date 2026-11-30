import { computed, onScopeDispose, ref, watch } from "vue";
import { defineStore } from "pinia";

type Preferences = {
  dark: boolean;
  glass: "liquid" | "quiet";
  motion: boolean;
};
const preferenceKey = "urban-rural:appearance:v2";
function readPreferences(): Partial<Preferences> {
  try {
    const value = JSON.parse(localStorage.getItem(preferenceKey) || "{}");
    return value && typeof value === "object" ? value : {};
  } catch {
    return {};
  }
}
export const useUiStore = defineStore("ui", () => {
  const saved = readPreferences();
  const dark = ref(saved.dark === true);
  const glass = ref<"liquid" | "quiet">(
    saved.glass === "quiet" ? "quiet" : "liquid",
  );
  const motion = ref(saved.motion !== false);
  const settingsOpen = ref(false);
  const media = window.matchMedia("(prefers-reduced-motion: reduce)");
  const systemReduced = ref(media.matches);
  function updateSystem(event: MediaQueryListEvent) {
    systemReduced.value = event.matches;
  }
  media.addEventListener("change", updateSystem);
  onScopeDispose(() => media.removeEventListener("change", updateSystem));
  const motionEnabled = computed(() => motion.value && !systemReduced.value);
  watch(
    [dark, glass, motion, systemReduced],
    () => {
      const root = document.documentElement;
      root.dataset.theme = dark.value ? "dark" : "light";
      root.dataset.glass = glass.value;
      root.dataset.motion = motionEnabled.value ? "on" : "off";
      try {
        localStorage.setItem(
          preferenceKey,
          JSON.stringify({
            dark: dark.value,
            glass: glass.value,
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
    glass,
    motion,
    settingsOpen,
    systemReduced,
    motionEnabled,
    toasts,
    notify,
    dismiss,
  };
});
