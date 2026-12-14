import { metricDefs } from "./panel.ts";
import type { RecordRow } from "../types";

export const measures = [
  ...metricDefs.map(m => ({key: m.key, label: m.label.replace("居民人均",""), unit:"元/人"})),
  {key:"incomeRatio", label:"城乡收入比", unit:"倍"},
  {key:"consumptionRatio", label:"城乡消费比", unit:"倍"},
  {key:"incomeGap", label:"收入差额", unit:"元/人"},
  {key:"consumptionGap", label:"消费差额", unit:"元/人"},
  {key:"urbanRate", label:"城镇消费率", unit:"%"},
  {key:"ruralRate", label:"农村消费率", unit:"%"},
] as const;
export type Measure = typeof measures[number]["key"];
export type Condition = { key: Measure; op: "gt"|"lt"|"eq"|"gte"|"lte"; value: number | "" };
export function matches(row:RecordRow, query:string, conditions:Condition[]) {
  const term = query.trim().toLowerCase();
  if (!(`${row.city} ${row.year}`).toLowerCase().includes(term)) return false;
  return conditions.every(({key,op,value}) => {
    if (value === "") return true;
    const n = row[key];
    if (!Number.isFinite(n) || !Number.isFinite(value)) return false;
    switch (op) {
      case "gt": return n > value;
      case "lt": return n < value;
      case "eq": return n === value;
      case "gte": return n >= value;
      case "lte": return n <= value;
      default: return false;
    }
  });
}
export const rowId = (r:RecordRow) => r.city + "-" + r.year;
export function matrix(rows:RecordRow[], years:number[], key:Measure) {
  return Array.from(new Set(rows.map(r=>r.city))).map(city => ({
    city, values:years.map(year=>rows.find(r=>r.city===city && r.year===year)?.[key] ?? null),
  }));
}

export interface ChartPlan {
  cities:string[]; start:number; end:number; metric:Measure; kind:"line"|"bar";
  operator:Condition["op"]|null; threshold:number|null; method:"规则"|"Ollama";
}
export function planConditions(plan:ChartPlan):Condition[] {
  return plan.operator && plan.threshold!==null ? [{key:plan.metric,op:plan.operator,value:plan.threshold}] : [];
}
