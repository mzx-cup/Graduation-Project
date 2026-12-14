<script setup lang="ts">
import { computed, ref, watch } from "vue";
import {
  Play,
  Pause,
  ChevronLeft,
  ChevronRight,
  ChartBar,
} from "lucide-vue-next";
import { useDataStore } from "../store";
import { useUiStore } from "../ui";
import { useYearPlayback } from "../composables/useTimeline";
import { raceFrames } from "../domain/board";
import { measures, type Measure } from "../domain/explorer";
import { colors, fmt } from "../utils";
const props = defineProps<{ editing: boolean }>();
const metric = defineModel<Measure>({ required: true });
const store = useDataStore(),
  ui = useUiStore();
const year = ref(store.end);
const { playing, play, stop, seek, speed } = useYearPlayback(
  year,
  computed(() => store.end),
);
watch(
  [
    () => store.start,
    () => store.end,
    () => store.selected.join(),
    () => props.editing,
    metric,
  ],
  () => {
    stop();
    year.value = store.end;
  },
);
const result = computed(() =>
  raceFrames(store.rows, store.selected, store.years, metric.value),
);
const index = computed(() => store.years.indexOf(year.value));
const frame = computed(() => result.value.frames[index.value] ?? []);
const measure = computed(() => measures.find((m) => m.key === metric.value)!);
const show = (n: number) => fmt(n, measure.value.unit === "倍" ? 3 : 2);
</script>
<template>
  <section v-reveal class="glass race" aria-label="城市排名回放">
    <header>
      <div>
        <h3><ChartBar :size="19" />城市排名回放</h3>
        <p>{{ measure.label }} · {{ measure.unit }} · 按数值降序排列</p>
      </div>
      <select v-model="metric" aria-label="排名指标">
        <option v-for="m in measures" :key="m.key" :value="m.key">
          {{ m.label }}
        </option>
      </select>
      <strong class="date">{{ year }}</strong>
    </header>
    <TransitionGroup tag="ol" name="race-row" :css="ui.motionEnabled">
      <li
        v-for="r in frame"
        :key="r.city"
        :style="{ '--city': colors[r.city] }"
      >
        <span class="position">{{ r.rank ?? "—" }}</span><b>{{ r.city }}</b>
        <div class="track">
          <i
            :style="{
              left: result.zero * 100 + '%',
              transform: 'scaleX(' + r.fraction + ')',
            }"
          />
        </div>
        <strong :key="year + '-' + metric">{{
          r.value === null ? "缺测" : show(r.value)
        }}</strong>
      </li>
    </TransitionGroup>
    <div class="playback">
      <button
        :disabled="year <= store.start"
        aria-label="排名上一年"
        @click="seek(year - 1)"
      >
        <ChevronLeft :size="16" />
      </button>
      <button
        class="run"
        :disabled="store.start === store.end || !ui.motionEnabled"
        :aria-label="playing ? '暂停排名回放' : '播放城市排名'"
        @click="play"
      >
        <Pause v-if="playing" :size="16" /><Play v-else :size="16" />
      </button>
      <button
        :disabled="year >= store.end"
        aria-label="排名下一年"
        @click="seek(year + 1)"
      >
        <ChevronRight :size="16" />
      </button>
      <span>{{ store.start }}</span>
      <input
        type="range"
        aria-label="排名年份"
        :min="store.start"
        :max="store.end"
        :value="year"
        :disabled="store.end === store.start"
        @pointerdown="stop"
        @input="seek(Number(($event.target as HTMLInputElement).value))"
      />
      <span>{{ store.end }}</span>
      <select v-model.number="speed" aria-label="排名播放速度">
        <option v-for="n in [0.5, 1, 1.5, 2]" :value="n" :key="n">
          {{ n }}×
        </option>
      </select>
    </div>
    <p>
      {{
        frame.some((r) => r.value === null)
          ? "本年城市数据不全，暂不显示名次。"
          : ""
      }}各年共用同一刻度，回放只改变本图。{{
        !ui.motionEnabled ? "动效已关闭，可手动切换年份。" : ""
      }}
    </p>
  </section>
</template>
<style scoped lang="scss">
.race {
  border-radius: 18px;
  padding: 20px;
  margin-block: 18px;
  color: var(--text);
  font-variant-numeric: tabular-nums;
  border: 1px solid var(--edge);
  background: linear-gradient(115deg, var(--glass-strong), var(--glass));
}
header,
.playback,
h3,
button {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
h3 {
  font-size: 16px;
}
h3 svg,
.date {
  color: var(--blue);
}
p,
.playback {
  font-size: 12px;
  line-height: 1.6;
  color: var(--ink-muted);
}
p {
  margin-top: 6px;
}
header select {
  margin-left: auto;
}
.date {
  font-size: 32px;
  letter-spacing: -0.04em;
}
ol {
  display: grid;
  gap: 12px;
  padding: 0;
  margin: 22px 0;
}
li {
  display: grid;
  align-items: center;
  grid-template-columns: 28px 38px minmax(0, 1fr) 100px;
  gap: 12px;
  font-size: 14px;
}
.position {
  display: grid;
  place-content: center;
  width: 26px;
  height: 26px;
  border-radius: 9px;
  background: color-mix(in srgb, var(--city) 16%, var(--surface));
  font-weight: 600;
}
.track {
  height: 18px;
  border-radius: 6px;
  background: var(--track);
  overflow: hidden;
  position: relative;
}
i {
  position: absolute;
  top: 0;
  height: 100%;
  width: 100%;
  border-radius: 6px;
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--city) 68%, var(--surface)),
    var(--city)
  );
  transform-origin: left;
  transition: transform calc(var(--flow) * 1.5) var(--ease-flow);
}
li strong {
  text-align: right;
}
.race-row-move {
  transition: transform calc(var(--flow) * 1.55) var(--ease-flow);
}
.race-row-enter-active,
li strong {
  animation: readout var(--flow) var(--ease-flow);
}
@keyframes readout {
  from {
    opacity: 0.5;
    translate: 0 3px;
  }
}
.playback {
  padding-top: 12px;
  border-top: 1px solid var(--edge);
  gap: 6px;
}
button {
  justify-content: center;
  background: var(--field-bg);
  color: var(--text);
  width: 32px;
  height: 32px;
  border-radius: 50%;
  border: 1px solid var(--edge);
}
button.run {
  color: white;
  background: #3468d8;
}
button:disabled {
  opacity: 0.46;
}
input {
  flex: 1;
  min-width: 64px;
  cursor: pointer;
}
@media (max-width: 640px) {
  .race {
    padding: 14px;
  }
  li {
    gap: 6px;
    grid-template-columns: 24px 30px minmax(0, 1fr) 78px;
    font-size: 12px;
  }
  .date {
    font-size: 23px;
  }
  header select {
    margin: 0;
  }
  header > div {
    width: 100%;
  }
  .playback span {
    display: none;
  }
  .playback select {
    padding: 4px;
    font-size: 11px;
  }
}
</style>
