import {
  LayoutDashboard,
  PanelsTopLeft,
  ChartNoAxesCombined,
  ShoppingBag,
  ArrowLeftRight,
  Waypoints,
  Hexagon,
  Table2,
  BookOpen,
  Workflow,
  Network,
  Map,
  NotebookPen,
  LibraryBig,
} from "lucide-vue-next";
export const nav = [
  {
    path: "overview",
    label: "数据概览",
    en: "Overview",
    icon: LayoutDashboard,
  },
  {
    path: "dashboard",
    label: "我的仪表盘",
    en: "Dashboard",
    icon: PanelsTopLeft,
  },
  {
    path: "income",
    label: "收入分析",
    en: "Income",
    icon: ChartNoAxesCombined,
  },
  {
    path: "consumption",
    label: "消费分析",
    en: "Consumption",
    icon: ShoppingBag,
  },
  {
    path: "gap",
    label: "城乡差距",
    en: "Urban–rural gap",
    icon: ArrowLeftRight,
  },
  {
    path: "correlation",
    label: "相关性分析",
    en: "Correlation",
    icon: Waypoints,
  },
  { path: "evaluation", label: "综合评价", en: "Evaluation", icon: Hexagon },
  { path: "mining", label: "挖掘分析", en: "Data mining", icon: Network },
];

export const resources = [
  { path: "district-map", label: "区县地图", en: "District map", icon: Map },
  { path: "pipeline", label: "数据工程", en: "Pipeline", icon: Workflow },
  { path: "data", label: "数据与来源", en: "Data table", icon: Table2 },
  { path: "library", label: "文献检索", en: "Library PDF", icon: LibraryBig },
  { path: "brief", label: "研究简报", en: "Research brief", icon: NotebookPen },
  { path: "methods", label: "研究方法", en: "Methods", icon: BookOpen },
];
export const pages = [...nav, ...resources];
