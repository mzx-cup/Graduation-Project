<script setup lang="ts">
import { ref } from "vue";
import { useUiStore } from "../ui";
const props = defineProps<{
  storage: string;
  version?: string;
  capture: () => unknown;
  legacy?: string;
}>();
const emit = defineEmits<{ restore: [payload: unknown] }>();
type Entry = { name: string; version?: string; payload: unknown };
const ui = useUiStore();
const entries = ref<Entry[]>([]),
  name = ref(""),
  active = ref(""),
  removing = ref(false);
function load() {
  try {
    const saved = localStorage.getItem(props.storage);
    if (saved) {
      const list = JSON.parse(saved);
      if (!Array.isArray(list) || list.some((e) => typeof e?.name !== "string"))
        throw Error();
      entries.value = list;
    } else if (props.legacy) {
      const old = JSON.parse(localStorage.getItem(props.legacy) ?? "null");
      if (old)
        entries.value = [
          { name: "上次保存的视图", version: old.version, payload: old },
        ];
    }
  } catch {
    ui.notify("本地视图无法读取，请检查浏览器存储", "info");
  }
}
load();
function write(next: Entry[]) {
  try {
    localStorage.setItem(props.storage, JSON.stringify(next));
    entries.value = next;
    return true;
  } catch {
    ui.notify("保存失败，请检查浏览器存储空间", "error");
    return false;
  }
}
function save() {
  const title = name.value.trim();
  if (!title) return ui.notify("请输入视图名称", "info");
  if (entries.value.some((e) => e.name === title))
    return ui.notify("名称已存在，请使用新名称", "info");
  if (
    write([
      ...entries.value,
      {
        name: title,
        version: props.version,
        payload: JSON.parse(JSON.stringify(props.capture())),
      },
    ])
  ) {
    active.value = title;
    name.value = "";
    removing.value = false;
    ui.notify("已保存到当前浏览器");
  }
}
function restore() {
  const entry = entries.value.find((e) => e.name === active.value);
  if (!entry) return;
  if (entry.version !== props.version)
    return ui.notify("发布版本已变更，不能恢复旧数据视图", "info");
  emit("restore", JSON.parse(JSON.stringify(entry.payload)));
}
function remove() {
  if (write(entries.value.filter((e) => e.name !== active.value))) {
    active.value = "";
    removing.value = false;
  }
}
</script>
<template>
  <details class="named-views">
    <summary>我的视图 · {{ entries.length }}</summary>
    <div class="view-tools">
      <input
        v-model="name"
        placeholder="输入新视图名称"
        maxlength="32"
        aria-label="视图名称"
        @keydown.enter.prevent="save"
      />
      <button :disabled="!name.trim()" @click="save">保存视图</button>
      <select
        v-model="active"
        aria-label="选择已存视图"
        @change="removing = false"
      >
        <option value="">选择已存视图</option>
        <option v-for="e in entries" :key="e.name" :value="e.name">
          {{ e.name }}
        </option>
      </select>
      <button :disabled="!active" @click="restore">恢复视图</button>
      <button v-if="!removing" :disabled="!active" @click="removing = true">
        删除
      </button>
      <template v-else
        ><button @click="remove">确认删除「{{ active }}」</button
        ><button @click="removing = false">取消</button></template
      >
    </div>
  </details>
</template>
