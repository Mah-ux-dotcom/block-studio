/** Slides for a slideshow / motion comic made from a job's finished comic pages (comic/layout.json). */
export interface LayoutPage { index: number; width: number; height: number; readingOrder?: string; panels: { index: number; rect: number[] }[]; balloons?: { panel: number; lines?: string[]; speaker?: string }[] }
export interface Slide { page: number; panel: number | null; crop: [number, number, number, number] | null; seconds: number; text: string }

/** Seconds a reader needs: a beat to look, then about 3.5 words a second of lettering. */
export function readingSeconds(words: number, base = 2.5) { return Math.round((base + words / 3.5) * 10) / 10; }

/**
 * One slide per panel in reading order (a motion comic), each opening with its page, or one slide per page.
 * Crops are [x, y, width, height] in page pixels, grown a little so the panel border shows.
 */
export function planSlides(pages: LayoutPage[], by: "panel" | "page" = "panel", pageSeconds = 3): Slide[] {
 const slides: Slide[] = [];
 for (const pg of pages) {
  const words = (i: number | null) => (pg.balloons || []).filter(b => i === null || b.panel === i).flatMap(b => b.lines || []).join(" ").split(/\s+/).filter(Boolean).length;
  const text = (i: number | null) => (pg.balloons || []).filter(b => i === null || b.panel === i).map(b => (b.speaker ? b.speaker + ": " : "") + (b.lines || []).join(" ")).join("\n");
  if (by === "page" || !pg.panels.length) { slides.push({ page: pg.index, panel: null, crop: null, seconds: Math.max(pageSeconds, readingSeconds(words(null), 3)), text: text(null) }); continue; }
  slides.push({ page: pg.index, panel: null, crop: null, seconds: pageSeconds, text: "" });
  for (const p of pg.panels) {
   const [x, y, w, h] = p.rect; const m = 12;
   const x0 = Math.max(0, x - m), y0 = Math.max(0, y - m), x1 = Math.min(pg.width, x + w + m), y1 = Math.min(pg.height, y + h + m);
   const even = (n: number) => Math.floor(n / 2) * 2;
   slides.push({ page: pg.index, panel: p.index, crop: [even(x0), even(y0), even(x1 - x0), even(y1 - y0)], seconds: readingSeconds(words(p.index)), text: text(p.index) });
  }
 }
 return slides;
}

/** PhotoStage / any slideshow app: a plain list of the slides, in order, with their timing. */
export function slideList(slides: Slide[], files: string[]) {
 return slides.map((s, i) => [String(i + 1).padStart(3, "0"), files[i], s.seconds.toFixed(1) + " s", s.panel === null ? "page " + s.page : "page " + s.page + ", panel " + (s.panel + 1), s.text.replace(/\n/g, " / ")].join("\t")).join("\n");
}
