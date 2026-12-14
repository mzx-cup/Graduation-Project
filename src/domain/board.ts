import { measures, type Measure } from "./explorer.ts";
import type { RecordRow } from "../types";

export const kinds = {
  line: "趋势线",
  bar: "分组柱",
  slope: "首尾斜率图",
  rank: "排名变化",
};
export type Card = {
  id: string;
  metric: Measure;
  kind: keyof typeof kinds;
  wide: boolean;
  span?: number;
  height?: number;
};
export const initialCards = (): Card[] => [
  { id: "income", metric: "ruralIncome", kind: "line", wide: false },
  { id: "gap", metric: "incomeRatio", kind: "slope", wide: false },
  { id: "expense", metric: "urbanConsumption", kind: "bar", wide: false },
  { id: "rank", metric: "ruralRate", kind: "rank", wide: false },
];
export function validCards(x: unknown): x is Card[] {
  return (
    Array.isArray(x) &&
    x.length > 0 &&
    x.length <= 10 &&
    x.every(
      (c) =>
        c &&
        typeof c.id === "string" &&
        typeof c.wide === "boolean" &&
        (c.span === undefined ||
          (Number.isInteger(c.span) && c.span >= 4 && c.span <= 12)) &&
        (c.height === undefined ||
          (Number.isInteger(c.height) && c.height >= 320 && c.height <= 640)) &&
        Object.hasOwn(kinds, c.kind) &&
        measures.some((m) => m.key === c.metric),
    ) &&
    new Set(x.map((c) => c.id)).size === x.length
  );
}
export function move<T>(items: T[], from: number, to: number) {
  const next = [...items];
  if (from >= 0 && to >= 0 && from < next.length && to < next.length)
    next.splice(to, 0, ...next.splice(from, 1));
  return next;
}
export function boardSeries(
  card: Card,
  rows: RecordRow[],
  cities: string[],
  years: number[],
) {
  const axis =
    card.kind === "slope" && years.length > 1
      ? [years[0], years.at(-1)!]
      : years;
  const grid = cities.map((city) =>
    axis.map(
      (y) =>
        rows.find((r) => r.city === city && r.year === y)?.[card.metric] ??
        null,
    ),
  );
  const data = grid.map((row, i) => ({
    name: cities[i],
    data: row.map((value, j) => {
      if (card.kind !== "rank" || value === null) return value;
      // Comparable ranks require all selected cities. Ties share their rank.
      if (grid.some((other) => other[j] === null)) return null;
      return 1 + grid.filter((other) => other[j]! > value).length;
    }),
  }));
  return { axis, data };
}
export function boardEvidence(
  cards: Card[],
  rows: RecordRow[],
  cities: string[],
  years: number[],
) {
  return cards.map((card) => {
    const { axis, data } = boardSeries(card, rows, cities, years);
    const m = measures.find((x) => x.key === card.metric)!;
    return {
      指标: m.label,
      图形: kinds[card.kind],
      单位: card.kind === "rank" ? "按值降序名次" : m.unit,
      年份: axis,
      序列: data,
    };
  });
}

export interface LayoutHistory {
  frames: string[];
  cursor: number;
}
// Each frame is a value snapshot, independent of Vue's mutable card proxies.
export function remember(history: LayoutHistory, frame: string): LayoutHistory {
  if (history.frames[history.cursor] === frame) return history;
  const frames = [...history.frames.slice(0, history.cursor + 1), frame].slice(
    -31,
  );
  return { frames, cursor: frames.length - 1 };
}

export function sizeCard(card: Card, span: number, height: number): Card {
  const width = Math.max(4, Math.min(12, Math.round(span)));
  return {
    ...card,
    wide: width === 12,
    span: width,
    height: Math.min(640, Math.max(320, Math.round(height))),
  };
}

export function raceFrames(
  rows: RecordRow[],
  cities: string[],
  years: number[],
  metric: Measure,
) {
  const data = rows.filter(
    (r) => cities.includes(r.city) && years.includes(r.year),
  );
  const values = data.map((r) => r[metric]).filter(Number.isFinite);
  const min = Math.min(0, ...values),
    max = Math.max(0, ...values);
  const range = max - min || 1;
  const zero = -min / range;
  const frames = years.map((year) => {
    const current = cities.map((city) => ({
      city,
      value:
        data.find((r) => r.city === city && r.year === year)?.[metric] ?? null,
    }));
    const complete = current.every((r) => r.value !== null);
    return current
      .sort((a, b) => (b.value ?? -Infinity) - (a.value ?? -Infinity))
      .map((r, _index, list) => ({
        ...r,
        rank: complete
          ? 1 + list.findIndex((other) => other.value === r.value)
          : null,
        fraction: (r.value ?? 0) / range,
      }));
  });
  return { zero, frames };
}
