import printStyles from "./briefPrint.css?inline";

export async function printBrief(content: HTMLElement) {
  const frame = document.createElement("iframe");
  frame.title = "研究简报 PDF 排版";
  frame.tabIndex = -1;
  frame.setAttribute("aria-hidden", "true");
  Object.assign(frame.style, {position: "fixed", width: "1px", height: "1px", border: "0", top: "0", left: "0", pointerEvents: "none"});
  const documentReady = new Promise<void>((resolve) => frame.addEventListener("load", () => resolve(), {once: true}));
  frame.srcdoc = `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><title>城乡数据研究简报</title><style>${printStyles}</style></head><body>${content.innerHTML}</body></html>`;
  document.body.append(frame);
  try {
    await documentReady;
    const doc = frame.contentDocument;
    const view = frame.contentWindow;
    if (!doc || !view || !doc.querySelector(".report-entry")) throw new Error("没有可导出的简报条目");
    await Promise.all([doc.fonts.ready, ...Array.from(doc.images, (image) => image.decode())]);
    view.addEventListener("afterprint", () => frame.remove(), {once: true});
    view.focus();
    view.print();
  } catch (error) {
    frame.remove();
    throw error;
  }
}
