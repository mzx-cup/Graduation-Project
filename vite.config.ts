import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";
export default defineConfig({
  server:{proxy:{'/api':{target:'http://127.0.0.1:8000',changeOrigin:true}}},
  plugins: [vue()],
  build: {
    chunkSizeWarningLimit: 1100,
    rollupOptions: { output: { manualChunks: { charts: ["echarts"] } } },
  },
});
