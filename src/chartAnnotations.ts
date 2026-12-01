import type { PointTrace } from "./pointDetails";

export const annotationKinds = ["口径调整", "异常波动", "背景事件"] as const;
export type ChartAnnotation = {
  id: string;
  metric: PointTrace["metric"];
  year: number;
  city: string;
  kind: typeof annotationKinds[number];
  title: string;
  detail: string;
  url: string;
};
export const annotationsChanged = "urban-rural:annotations-changed";
const storageKey = "urban-rural:trend-annotations:v1";

export function readAnnotations(): ChartAnnotation[] {
  try {
    const value = JSON.parse(localStorage.getItem(storageKey) ?? "[]");
    return Array.isArray(value) ? value : [];
  } catch { return []; }
}

export function writeAnnotations(items: ChartAnnotation[]) {
  try {
    localStorage.setItem(storageKey, JSON.stringify(items));
    window.dispatchEvent(new Event(annotationsChanged));
    return true;
  } catch { return false; }
}
