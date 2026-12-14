import type { Metric, RecordRow } from "../types";
import { avgOrNull, growthPct } from "../utils.ts";

export const metricDefs = [
  { key: "urbanIncome", label: "城镇居民人均可支配收入" },
  { key: "ruralIncome", label: "农村居民人均可支配收入" },
  { key: "urbanConsumption", label: "城镇居民人均消费支出" },
  { key: "ruralConsumption", label: "农村居民人均消费支出" },
] satisfies { key: Metric; label: string }[];

export const modes = {
  complete: "完整城市样本",
  paired: "首尾共有城市",
  available: "逐年可用城市",
};
export type SampleMode = keyof typeof modes;

export function summarizePanel(rows: RecordRow[], cities: string[], years: number[], mode: SampleMode) {
  const byYear = new Map(years.map(year => [year, new Map<string, RecordRow>()]));
  for (const row of rows) {
    if (cities.includes(row.city)) byYear.get(row.year)?.set(row.city, row);
  }
  const annual = [...byYear.values()];
  const first = annual[0], last = annual.at(-1);
  const common = cities.filter(c => first?.has(c) && last?.has(c));
  const cohort = mode === "paired" ? common : cities;
  const samples = annual.map(year => {
    const sample = cohort.flatMap(c => year.get(c) ?? []);
    return mode === "available" || sample.length === cohort.length ? sample : [];
  });
  const base = samples[0] ?? [], latest = samples.at(-1) ?? [];
  const comparable = years.length > 1 && base.length > 0 &&
    base.length === latest.length && base.every((r,i) => r.city === latest[i]?.city);
  const actual = annual.reduce((n, year) => n + year.size, 0);
  const expected = cities.length * years.length;
  const missing = years.flatMap((year, i) => {
    const absent = cities.filter(c => !annual[i].has(c));
    return absent.length ? [{year, absent}] : [];
  });
  const kpis = metricDefs.map(m => {
    const series = samples.map(group => avgOrNull(group.map(row => row[m.key])));
    const value = series.at(-1) ?? null;
    return { ...m, series, value, growth: comparable ? growthPct(series[0], value) : null };
  });
  const ratio = (group: RecordRow[]) => avgOrNull(group.map(r => r.incomeRatio));
  const avgRatio = ratio(latest);
  const ratioChange = comparable ? ratio(base)! - avgRatio! : null;
  const note = !latest.length ? "期末无符合口径的观测"
    : years.length === 1 ? "单年观察"
    : !comparable ? "首尾样本不可比" : "基期值不可计算";
  return {actual, expected, missing, kpis, avgRatio, ratioChange, note,
    sampleLabel: latest.map(r => r.city).join("、") || "无可用城市",
    coverage: expected ? +(100 * actual / expected).toFixed(2) : 0};
}

/** A one-year change needs two adjacent observations from the same city. */
export function annualPairs(rows: RecordRow[], x: Metric, y: Metric, difference: boolean): number[][] {
  const sorted = [...rows].sort((a, b) => a.year - b.year);
  if (!difference) return sorted.map(r => [r[x], r[y], r.year]);
  return sorted.flatMap((r, i) => {
    const prior = sorted[i-1];
    return prior && prior.city === r.city && prior.year === r.year - 1
      ? [[r[x] - prior[x], r[y] - prior[y], r.year]] : [];
  });
}

export function incomeEvidence(rows: RecordRow[], cities: string[], start: number, end: number) {
  if (start >= end) return [];
  return cities.flatMap(city => {
    const a = rows.find(r => r.city === city && r.year === start);
    const b = rows.find(r => r.city === city && r.year === end);
    if (!a || !b || ![a.incomeRatio,b.incomeRatio,a.incomeGap,b.incomeGap].every(Number.isFinite)) return [];
    return [{city, a, b, delta: b.incomeGap - a.incomeGap,
      opposite: b.incomeRatio < a.incomeRatio && b.incomeGap > a.incomeGap}];
  });
}
