import type { RecordRow } from "../types";
import type { Measure } from "./explorer";
export type MatrixMode = "value" | "delta";
export function compareGrid(
  rows: RecordRow[],
  cities: string[],
  years: number[],
  key: Measure,
  mode: MatrixMode,
) {
  const table = cities.map((city) => {
    const records = new Map(
      rows.filter((r) => r.city === city).map((r) => [r.year, r[key]]),
    );
    const cells = years.map((year) => {
      const now = records.get(year),
        prev = records.get(year - 1);
      const value =
        now == null
          ? null
          : mode === "value"
            ? now
            : prev == null || !years.includes(year - 1)
              ? null
              : now - prev;
      return { year, city, value };
    });
    return { city, cells };
  });
  const values = table.flatMap((r) =>
    r.cells.flatMap((c) => (c.value === null ? [] : [c.value])),
  );
  const min = values.length ? Math.min(...values) : 0,
    max = values.length ? Math.max(...values) : 0;
  const bound = Math.max(Math.abs(min), Math.abs(max));
  return {
    table,
    min,
    max,
    count: values.length,
    bound,
    shade: (v: number) =>
      mode === "delta"
        ? bound
          ? v / bound
          : 0
        : min === max
          ? 0.5
          : (v - min) / (max - min),
  };
}
