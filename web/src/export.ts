// Export rendered document content and assets locally; no uploads or runtime code.
async function dataUrl(url: string): Promise<string> {
  const response = await fetch(url);
  if (!response.ok) throw new Error("无法读取导出资源");
  const blob = await response.blob();
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = reject;
    reader.readAsDataURL(blob);
  });
}
export async function exportHtml() {
  const original = document.querySelector("article");
  if (!original) throw new Error("没有可导出的文档");
  const clone = original.cloneNode(true) as HTMLElement;
  const inputs = original.querySelectorAll("textarea");
  clone.querySelectorAll("textarea").forEach((node, index) => {
    const pre = document.createElement("pre");
    pre.textContent = inputs[index].value;
    pre.className = "export-source";
    node.replaceWith(pre);
  });
  const canvases = original.querySelectorAll("canvas");
  clone.querySelectorAll("canvas").forEach((node, index) => {
    const image = document.createElement("img");
    image.src = canvases[index].toDataURL("image/png");
    image.alt = "教材当前页";
    node.replaceWith(image);
  });
  clone
    .querySelectorAll(".tools,.block-toolbar,iframe,.textLayer,small")
    .forEach((node) => node.remove());
  for (const image of clone.querySelectorAll("img")) {
    if (!image.src.startsWith("data:")) image.src = await dataUrl(image.src);
  }
  const urlPattern = /url\(["']?([^"')]+)["']?\)/g;
  let css = Array.from(document.styleSheets)
    .map((sheet) =>
      Array.from(sheet.cssRules)
        .map((rule) => rule.cssText)
        .join("\n")
        .replace(urlPattern, (full, resource: string) => {
          if (resource.startsWith("data:")) return full;
          if (resource.startsWith("#") || resource.toLowerCase().startsWith("%23"))
            return `url("#${resource.replace(/^(#|%23)/i, "")}")`;
          return `url("${new URL(resource, sheet.href || document.baseURI).href}")`;
        }),
    )
    .join("\n");
  const matches = [...css.matchAll(urlPattern)];
  const embedded = new Map<string, string>();
  for (const match of matches) {
    if (match[1].startsWith("#") || match[1].startsWith("data:")) continue;
    const url = new URL(match[1], document.baseURI);
    if (url.origin === location.origin) {
      if (!embedded.has(url.href)) embedded.set(url.href, await dataUrl(url.href));
      css = css.replaceAll(match[0], `url("${embedded.get(url.href)}")`);
    }
  }
  css +=
    "\nbody{background:white}article{max-width:1000px!important;margin:auto;padding:24px}.export-source{white-space:pre-wrap;font-family:monospace}.block{break-inside:avoid}.pdf-page img{max-width:100%}";
  const html =
    '<!doctype html><html lang="zh-CN"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; img-src data:; style-src \'unsafe-inline\'; font-src data:"><title>Math Notebook 导出</title><style>' +
    css.replaceAll("</style", "<\\/style") +
    "</style></head><body>" +
    clone.outerHTML +
    "</body></html>";
  const url = URL.createObjectURL(new Blob([html], { type: "text/html;charset=utf-8" }));
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "math-notebook.html";
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
