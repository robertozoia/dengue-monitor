let tip: HTMLDivElement | null = null;

export function showTip(ev: MouseEvent, html: string) {
  if (!tip) {
    tip = document.createElement("div");
    tip.id = "tooltip";
    document.body.append(tip);
  }
  tip.innerHTML = html;
  tip.style.display = "block";
  const pad = 14;
  const { innerWidth: w, innerHeight: h } = window;
  const r = tip.getBoundingClientRect();
  let x = ev.clientX + pad, y = ev.clientY + pad;
  if (x + r.width > w - 8) x = ev.clientX - r.width - pad;
  if (y + r.height > h - 8) y = ev.clientY - r.height - pad;
  tip.style.left = `${x}px`;
  tip.style.top = `${y}px`;
}

export function hideTip() {
  if (tip) tip.style.display = "none";
}
