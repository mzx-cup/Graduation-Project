<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";

const props = defineProps<{ surface: HTMLElement | null }>();
const map = ref("");
let observer: ResizeObserver | undefined;
let redraw: ReturnType<typeof setTimeout> | undefined;

function draw(width: number, height: number) {
  // Encode the rounded rectangle's outward normal in the displacement map.
  const canvas = document.createElement("canvas");
  canvas.width = Math.ceil(width / 2);
  canvas.height = Math.ceil(height / 2);
  const context = canvas.getContext("2d");
  if (!context || !canvas.width || !canvas.height) return;
  const image = context.createImageData(canvas.width, canvas.height);
  function distance(x: number, y: number) {
    const radius = 22;
    const dx = Math.abs(x - width / 2) - width / 2 + radius;
    const dy = Math.abs(y - height / 2) - height / 2 + radius;
    return Math.hypot(Math.max(dx, 0), Math.max(dy, 0)) + Math.min(Math.max(dx, dy), 0) - radius;
  }
  for (let y = 0; y < canvas.height; y++) {
    for (let x = 0; x < canvas.width; x++) {
      const px = (x + 0.5) * width / canvas.width;
      const py = (y + 0.5) * height / canvas.height;
      const edge = Math.max(0, 1 + distance(px, py) / 20) ** 2;
      const i = (y * canvas.width + x) * 4;
      image.data[i] = 128 - 110 * edge * (distance(px + 1, py) - distance(px - 1, py)) / 2;
      image.data[i + 1] = 128 - 110 * edge * (distance(px, py + 1) - distance(px, py - 1)) / 2;
      image.data[i + 3] = 255;
    }
  }
  context.putImageData(image, 0, 0);
  map.value = canvas.toDataURL();
}

onMounted(() => {
  if (!props.surface || !CSS.supports("backdrop-filter", "url(#liquid-sidebar)")) return;
  observer = new ResizeObserver(([entry]) => {
    if (!entry) return;
    clearTimeout(redraw);
    redraw = setTimeout(() => {
      const box = entry.target.getBoundingClientRect();
      draw(box.width, box.height);
    }, map.value ? 85 : 0);
  });
  observer.observe(props.surface);
});
onBeforeUnmount(() => { observer?.disconnect(); clearTimeout(redraw); });
</script>

<template>
  <svg class="liquid-filter" width="0" height="0" aria-hidden="true">
    <filter v-if="map" id="liquid-sidebar" x="0%" y="0%" width="100%" height="100%" color-interpolation-filters="sRGB">
      <feImage :href="map" x="0" y="0" width="100%" height="100%" preserveAspectRatio="none" result="lens" />
      <feDisplacementMap in="SourceGraphic" in2="lens" scale="31" xChannelSelector="R" yChannelSelector="G" />
    </filter>
  </svg>
</template>

<style scoped>
.liquid-filter { position: absolute; pointer-events: none; }
</style>
