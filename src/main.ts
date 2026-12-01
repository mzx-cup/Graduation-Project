import { createApp } from "vue";
import { createPinia } from "pinia";
import { createRouter, createWebHashHistory } from "vue-router";
import App from "./App.vue";
import Workspace from "./Workspace.vue";
import DataEngineering from './DataEngineering.vue';
import MiningAnalysis from './MiningAnalysis.vue';
import "./style.scss";
const paths = [
  "overview",
  "income",
  "consumption",
  "gap",
  "correlation",
  "evaluation",
  "data",
  "methods",
];
const router = createRouter({
  history: createWebHashHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: "/", redirect: "/overview" },
    {path:'/pipeline',component:DataEngineering},
    {path:'/mining',component:MiningAnalysis},
    {path:'/uploads',redirect:{path:'/pipeline',query:{tab:'upload'}}},
    {path:'/brief',component:() => import('./ResearchBrief.vue')},
    {path:'/district-map',component:() => import('./DistrictMap.vue')},
    ...paths.map((path) => ({ path: `/${path}`, component: Workspace })),
    { path: "/:pathMatch(.*)*", redirect: "/overview" },
  ],
});
createApp(App).use(createPinia()).use(router).mount("#app");

if (import.meta.env.DEV && new URLSearchParams(location.search).has('profile')) {
  import('./dev/performanceProbe').then(({startRenderingProbe})=>startRenderingProbe());
}
