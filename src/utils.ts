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
