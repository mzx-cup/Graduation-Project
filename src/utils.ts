export const colors: Record<string, string> = {
  重庆: "#4285fa",
  北京: "#9670ed",
  上海: "#40b998",
  天津: "#f5a252",
  全国: "#7d899f",
};
export const fmt = (n: number, digits = 0) =>
  n.toLocaleString("zh-CN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
export const avg = (xs: number[]) =>
  xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 0;
/** 平均值，但空集返回 null 而不是 0：缺测年份不能当作 0 参与后续比值计算。 */
export const avgOrNull = (xs: number[]): number | null =>
  xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null;
/**
 * 累计变化百分比。基期为 0、缺失或非有限值时返回 null——
 * 此时增长率在数学上无定义，必须显示为“不可计算”，不能显示 Infinity。
 */
export function growthPct(
  from: number | null | undefined,
  to: number | null | undefined,
): number | null {
  if (from == null || to == null) return null;
  if (!Number.isFinite(from) || !Number.isFinite(to)) return null;
  if (from <= 0) return null;
  const g = (to / from - 1) * 100;
  return Number.isFinite(g) ? g : null;
}
export function pearson(xs: number[], ys: number[]): number | null {
  if (xs.length < 3) return null;
  const mx = avg(xs),
    my = avg(ys);
  const num = xs.reduce((s, x, i) => s + (x - mx) * (ys[i]! - my), 0);
  const den = Math.sqrt(
    xs.reduce((s, x) => s + (x - mx) ** 2, 0) *
      ys.reduce((s, y) => s + (y - my) ** 2, 0),
  );
  return den ? num / den : null;
}
export const diff = (xs: number[]) => xs.slice(1).map((v, i) => v - xs[i]!);
export function downloadText(
  name: string,
  content: string,
  type = "text/plain;charset=utf-8",
) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export const csvCell = (x: unknown) =>
  `"${String(x ?? "").replaceAll('"', '""')}"`;
