import type { ChartAnnotation } from "./chartAnnotations";

export type PointTrace = {
  metric: "可支配收入" | "消费支出";
  unit: string;
  city?: string;
  region?: string;
  year?: number;
  population?: string;
};
export type ChartPoint = {
  key: string;
  title: string;
  label: string;
  context: string;
  values: (string | number)[];
  unit?: string;
  metric?: PointTrace["metric"];
  city?: string;
  region?: string;
  year?: number;
  population?: string;
  cities: string[];
  start: number;
  end: number;
  version?: string;
};
export type ChartOrigin = { label: string; url?: string; version?: string };
export type ChartQuestion = {
  title: string;
  evidence: string;
  context: string;
  preview?: string;
  origin: ChartOrigin;
  annotations?: ChartAnnotation[];
};
type BriefBase = {
  id: string;
  note: string;
  preview?: string;
  annotations?: ChartAnnotation[];
};
export type BriefEntry = BriefBase & ({
  point: ChartPoint;
  source?: {url: string; locator: string};
} | {
  analysis: { title: string; context: string; origin: ChartOrigin; content: string; model?: string };
});
const briefKey = "urban-rural:research-brief:v1";
export const briefAdded = "urban-rural:brief-added";
export const pointValue = (point:ChartPoint) => point.values.map(value =>
  typeof value === "number" ? new Intl.NumberFormat("zh-CN", {maximumFractionDigits:6}).format(value) : value
).join(" / ");

export function readBrief(): BriefEntry[] {
  try {
    const value = JSON.parse(localStorage.getItem(briefKey) ?? "[]");
    return Array.isArray(value) ? value : [];
  } catch { return []; }
}
export function writeBrief(entries: BriefEntry[]) {
  try { localStorage.setItem(briefKey, JSON.stringify(entries)); return true; }
  catch { return false; }
}
export function appendBrief(entry: Omit<Extract<BriefEntry, {point: ChartPoint}>, "id" | "note"> |
  Omit<Extract<BriefEntry, {analysis: unknown}>, "id" | "note">) {
  const entries = readBrief();
  if (entries.length >= 40) return "简报最多保存 40 条，请先整理已有条目";
  if (!writeBrief([...entries, {...entry, id: crypto.randomUUID(), note: ""}])) {
    return "无法保存研究简报，请确认浏览器存储可用";
  }
  window.dispatchEvent(new Event(briefAdded));
}
export function sourceUrl(url?: string) {
  return url && /^https?:\/\//i.test(url) ? url : undefined;
}

export function sourceCatalogUrl() {
  return new URL("#/data?tab=sources", location.href).href;
}

export function chartPreview(value?: string) {
  return value && value.length <= 160_000 && /^data:image\/jpeg;base64,[A-Za-z0-9+/=]+$/.test(value) ? value : undefined;
}

