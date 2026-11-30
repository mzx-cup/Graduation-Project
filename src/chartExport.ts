import type { ECharts } from "echarts/core";

function wrap(ctx: CanvasRenderingContext2D, text: string, width: number) {
  const lines: string[] = [];
  let line = "";
  for (const char of text) {
    if (ctx.measureText(line + char).width > width && line) {
      lines.push(line);
      line = char;
    } else line += char;
  }
  if (line) lines.push(line);
  return lines;
}
/** Add a caption and the actual selection to the chart's high resolution bitmap. */
export async function exportChartPng(
  chart: ECharts,
  title: string,
  context: string,
  dark: boolean,
) {
  const bg = dark ? "#172338" : "#ffffff",
    text = dark ? "#dde8fb" : "#293953";
  const image = new Image();
  image.src = chart.getDataURL({ pixelRatio: 2, backgroundColor: bg });
  await image.decode();
  const canvas = document.createElement("canvas"),
    ctx = canvas.getContext("2d");
  if (!ctx) throw new Error("浏览器暂不支持图片生成");
  canvas.width = image.width;
  ctx.font = '500 24px "PingFang SC",sans-serif';
  const titleLines = wrap(ctx, title, canvas.width - 64);
  const headerHeight = 64 + titleLines.length * 32;
  canvas.height = image.height + headerHeight + 58;
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = text;
  ctx.font = '500 24px "PingFang SC",sans-serif';
  titleLines.forEach((line, i) => ctx.fillText(line, 32, 42 + i * 32));
  ctx.fillStyle = dark ? "#a0b1ce" : "#75849c";
  ctx.font = '15px "PingFang SC",sans-serif';
  ctx.fillText(context, 32, headerHeight - 14, canvas.width - 64);
  ctx.drawImage(image, 0, headerHeight);
  ctx.font = '13px "PingFang SC",sans-serif';
  ctx.fillText(
    "城乡之间 · 数据来源及口径详见项目“数据与来源”页",
    32,
    canvas.height - 22,
    canvas.width - 64,
  );
  const blob = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob(resolve, "image/png"),
  );
  if (!blob) throw new Error("图片生成失败");
  const url = URL.createObjectURL(blob),
    link = document.createElement("a");
  link.href = url;
  link.download = `${title.replace(/[\\/:*?"<>|]/g, "_")}.png`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}
