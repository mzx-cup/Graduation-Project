<script setup lang="ts">
import { computed, ref } from "vue";
import { Cpu, X, RefreshCw, Check } from "lucide-vue-next";
import { useQuery } from "@tanstack/vue-query";
type Profile = "normal" | "light" | "deep";
type Snapshot = {
  online: boolean;
  busy: boolean;
  cpu: boolean;
  warning: string;
  installed: string[];
  profiles: Record<Profile, string | null>;
  loaded: {
    name: string;
    device: string;
    bytes: number;
    context: number | null;
  }[];
};
const props = defineProps<{ busy: boolean; profile: Profile; rate?: number }>();
const emit = defineEmits<{ choose: [mode: Profile, name: string] }>();
const dialog = ref<HTMLDialogElement>();
const choices = { normal: "普通问答", light: "轻量问答", deep: "深度分析" };
const profiles = Object.keys(choices) as Profile[];
const { data, isFetching, isError, refetch } = useQuery({
  queryKey: ["local-engine"],
  enabled: false,
  retry: false,
  queryFn: async ({ signal }): Promise<Snapshot> => {
    const res = await fetch("/api/chat/runtime", { signal, cache: "no-store" });
    if (!res.ok) throw Error("状态请求失败");
    return res.json();
  },
});
const status = computed(() =>
  isFetching.value
    ? "检测中…"
    : isError.value
      ? "检测失败"
      : !data.value?.online
        ? "未连接"
        : props.busy || data.value.busy
          ? "处理中"
          : "服务在线",
);
function open() {
  dialog.value?.showModal();
  void refetch();
}
function select(mode: Profile) {
  const name = data.value?.profiles[mode];
  if (!name || props.busy || !data.value?.installed.includes(name)) return;
  emit("choose", mode, name);
  dialog.value?.close();
}
defineExpose({ open });
</script>
<template>
  <dialog
    class="engine"
    ref="dialog"
    aria-label="本地 AI 引擎"
    @click.self="dialog?.close()"
  >
    <div class="engine-body">
      <header>
        <Cpu :size="21" />
        <h2>本地 AI 引擎</h2>
        <button
          aria-label="关闭引擎面板"
          class="icon-button"
          @click="dialog?.close()"
        >
          <X :size="18" />
        </button>
      </header>
      <div class="status" role="status">
        <i
          :class="{ online: data?.online && !isError, pending: isFetching }"
        />{{ status
        }}<button :disabled="isFetching" @click="refetch()">
          <RefreshCw :class="{ 'busy-spin': isFetching }" :size="14" />刷新状态
        </button>
      </div>
      <p v-if="isError">无法读取状态，请检查工作台服务。</p>
      <template v-else-if="data">
        <p v-if="data.warning">{{ data.warning }}</p>
        <h3>下一次问答</h3>
        <div class="modes">
          <button
            v-for="key in profiles"
            :key="key"
            :aria-pressed="profile === key"
            :disabled="
              busy ||
              isFetching ||
              !data.installed.includes(data.profiles[key] ?? '')
            "
            @click="select(key)"
          >
            <span
              >{{ choices[key]
              }}<small>{{ data.profiles[key] || "未配置" }}</small></span
            >
            <small
              v-if="
                data.online &&
                data.profiles[key] &&
                !data.installed.includes(data.profiles[key]!)
              "
              >未安装</small
            >
            <Check v-if="profile === key" :size="18" />
          </button>
        </div>
        <p>
          切换只影响当前会话的后续请求。深度分析耗时较长，首次使用可能需要加载模型。
        </p>
        <h3>运行快照</h3>
        <dl>
          <div>
            <dt>首轮设备策略</dt>
            <dd>{{ data.cpu ? "CPU" : "自动分配" }}</dd>
          </div>
          <div v-for="m in data.loaded" :key="m.name">
            <dt>{{ m.name }}</dt>
            <dd>
              {{ m.device }} · {{ (m.bytes / 1073741824).toFixed(2) }} GiB
              <span v-if="m.context">· 上下文 {{ m.context }}</span>
            </dd>
          </div>
          <div v-if="data.online && !data.loaded.length && !data.warning">
            <dt>工作台模型</dt>
            <dd>尚未加载</dd>
          </div>
          <div>
            <dt>最近一次模型生成速度</dt>
            <dd>{{ rate ? rate + " token/s" : "暂无记录" }}</dd>
          </div>
        </dl>
      </template>
    </div>
  </dialog>
</template>
<style lang="scss" scoped>
.engine {
  margin: auto;
  width: min(440px, 94vw);
  max-height: 88dvh;
  border-radius: 22px;
  padding: 0;
  border: 1px solid var(--edge);
  color: var(--text);
  background: var(--surface);
  box-shadow: 0 22px 85px #07193242;
  &::backdrop {
    background: #08182d55;
    backdrop-filter: blur(5px);
  }
  .engine-body {
    padding: 22px;
  }
  header,
  .status,
  .status button,
  .modes button,
  dl div {
    display: flex;
    align-items: center;
    gap: 9px;
  }
  header svg,
  .status button {
    color: var(--blue);
  }
  header button,
  .status button {
    margin-left: auto;
  }
  h2 {
    font-size: 18px;
  }
  h3 {
    font-size: 13px;
    margin: 18px 0 9px;
  }
  .status {
    padding: 10px 12px;
    margin: 15px 0 8px;
    font-size: 13px;
    border-radius: 12px;
    background: var(--accent-soft);
  }
  .status i {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #db8543;
    &.online {
      background: #22b187;
    }
    &.pending {
      background: var(--blue);
    }
  }
  .status button {
    background: none;
    font-size: 12px;
    padding: 4px;
  }
  .modes {
    display: grid;
    gap: 6px;
  }
  .modes button {
    justify-content: space-between;
    text-align: left;
    padding: 10px 14px;
    border: 1px solid var(--edge);
    border-radius: 12px;
    background: var(--field-bg);
    color: var(--text);
    font-size: 14px;
    transition:
      background var(--fast),
      border-color var(--fast);
    &:hover:not(:disabled),
    &[aria-pressed="true"] {
      border-color: var(--blue);
      color: var(--blue);
      background: var(--accent-soft);
    }
    &:disabled {
      opacity: 0.62;
      cursor: not-allowed;
    }
  }
  small,
  p,
  dl {
    font-size: 12px;
    line-height: 1.6;
    color: var(--ink-muted);
  }
  small {
    display: block;
  }
  p {
    margin-top: 9px;
  }
  dl div {
    justify-content: space-between;
    padding-block: 7px;
    border-top: 1px solid var(--edge);
  }
  dd {
    color: var(--text);
    font-variant-numeric: tabular-nums;
    text-align: right;
  }
}
</style>
