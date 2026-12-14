import {
  type Ref,
  computed,
  onBeforeUnmount,
  onMounted,
  ref,
  watch,
} from "vue";
import { useDataStore } from "../store";
import { useUiStore } from "../ui";

export function useTimeline() {
  const store = useDataStore();
  const limit = computed(() => store.dataset?.meta.endYear ?? store.end);
  return {
    ...useYearPlayback(
      computed({
        get: () => store.end,
        set: (value) => {
          store.end = value;
        },
      }),
      limit,
    ),
    limit,
  };
}

export function useYearPlayback(
  year: Ref<number>,
  limit: Readonly<Ref<number>>,
) {
  const store = useDataStore(),
    ui = useUiStore();
  const playing = ref(false),
    speed = ref(1);
  let timer: ReturnType<typeof setTimeout> | undefined;
  function stop() {
    clearTimeout(timer);
    timer = undefined;
    playing.value = false;
  }
  function seek(target: number) {
    stop();
    year.value = Math.min(limit.value, Math.max(store.start, target));
  }
  function queue() {
    clearTimeout(timer);
    if (!playing.value) return;
    timer = setTimeout(() => {
      if (document.hidden || !ui.motionEnabled || year.value >= limit.value)
        return stop();
      year.value++;
      if (year.value === limit.value) stop();
      else queue();
    }, 1400 / speed.value);
  }
  function play() {
    if (playing.value) return stop();
    if (!ui.motionEnabled)
      return ui.notify("动效已关闭，可拖动时间轴手动切换年份", "info");
    if (store.start >= limit.value) return;
    if (year.value >= limit.value) year.value = store.start;
    playing.value = true;
    queue();
  }
  watch(speed, queue);
  watch(
    [
      () => store.start,
      limit,
      () => ui.motionEnabled,
      () => store.selected.join(","),
    ],
    stop,
  );
  function pauseHidden() {
    if (document.hidden) stop();
  }
  onMounted(() => document.addEventListener("visibilitychange", pauseHidden));
  onBeforeUnmount(() => {
    stop();
    document.removeEventListener("visibilitychange", pauseHidden);
  });
  return { playing, play, seek, speed, stop };
}
