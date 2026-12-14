import { VueQueryPlugin } from "@tanstack/vue-query";
import { createApp } from "vue";
import { createPinia } from "pinia";
import { createRouter, createWebHashHistory } from "vue-router";
import { travel,reveal } from "./motion";
import App from "./App.vue";
import { pages } from "./navigation";

import "./style.scss";
const modules: Record<
  string,
  () => Promise<{ default: import("vue").Component }>
> = {
  library: () => import("./Library.vue"),
  dashboard: () => import("./Dashboard.vue"),
  pipeline: () => import("./DataEngineering.vue"),
  mining: () => import("./MiningAnalysis.vue"),
  brief: () => import("./ResearchBrief.vue"),
  "district-map": () => import("./DistrictMap.vue"),
};
const workspace = () => import("./Workspace.vue");
const router = createRouter({
  history: createWebHashHistory(),
  scrollBehavior: (to) =>
    to.path === "/data" && to.query.tab === "records" ? false : { top: 0 },
  routes: [
    { path: "/", redirect: "/overview" },
    {
      path: "/uploads",
      redirect: { path: "/pipeline", query: { tab: "upload" } },
    },
    ...pages.map(({ path }) => ({
      path: "/" + path,
      component: modules[path] ?? workspace,
      meta: {
        independent: ["library", "pipeline", "district-map", "brief"].includes(
          path,
        ),
      },
    })),
    { path: "/:pathMatch(.*)*", redirect: "/overview" },
  ],
});
createApp(App).directive("travel",travel).directive("reveal",reveal).use(createPinia()).use(VueQueryPlugin).use(router).mount("#app");

if (
  import.meta.env.DEV &&
  new URLSearchParams(location.search).has("profile")
) {
  import("./dev/performanceProbe").then(({ startRenderingProbe }) =>
    startRenderingProbe(),
  );
}
