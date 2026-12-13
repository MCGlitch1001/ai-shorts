// Finds captions and graphics that hang off the frame, so nothing gets cut. It runs the real drawing code on a canvas
// that only records boxes. build-video.ts calls it, so a cut-off is found before anything is rendered.
import fs from "node:fs";

type Draw = (ctx: CanvasRenderingContext2D, frame: number) => void;
export type Item = { name: (frame: number) => string; draw: Draw };
export type CutOff = { what: string; f0: number; f1: number; sides: Record<string, number> };

/** Text widths from the font's own tables (no kerning), since there is no canvas outside the browser. */
export const fontMeasure = (ttf: string) => {
  const b = fs.readFileSync(ttf);
  const tables: Record<string, number> = {};
  for (let i = 0; i < b.readUInt16BE(4); i++) tables[b.toString("latin1", 12 + i * 16, 16 + i * 16)] = b.readUInt32BE(20 + i * 16);
  const unitsPerEm = b.readUInt16BE(tables.head + 18), metrics = b.readUInt16BE(tables.hhea + 34);
  let map = 0; // the Unicode (format 4) character map
  for (let i = 0; i < b.readUInt16BE(tables.cmap + 2); i++) {
    const at = tables.cmap + b.readUInt32BE(tables.cmap + 8 + i * 8);
    if (b.readUInt16BE(at) === 4) map = at;
  }
  const n = b.readUInt16BE(map + 6) / 2;
  const glyph = (code: number) => {
    for (let s = 0; s < n; s++) {
      const end = b.readUInt16BE(map + 14 + s * 2), start = b.readUInt16BE(map + 16 + n * 2 + s * 2);
      if (code > end || code < start) continue;
      const delta = b.readUInt16BE(map + 16 + n * 4 + s * 2), rangeAt = map + 16 + n * 6 + s * 2, range = b.readUInt16BE(rangeAt);
      if (!range) return (code + delta) & 0xffff;
      const g = b.readUInt16BE(rangeAt + range + (code - start) * 2);
      return g ? (g + delta) & 0xffff : 0;
    }
    return 0;
  };
  return (s: string, size: number) => [...s].reduce((w, ch) => w + b.readUInt16BE(tables.hmtx + Math.min(glyph(ch.codePointAt(0)!), metrics - 1) * 4), 0) * size / unitsPerEm;
};

export const findCutOff = (items: Item[], frames: number, width: number, height: number, measure: (s: string, size: number) => number): CutOff[] => {
  const found = new Map<string, CutOff>();
  let what = "", frame = 0;
  const box = (x0: number, y0: number, x1: number, y1: number) => {
    const over = Object.entries({ left: -x0, top: -y0, right: x1 - width, bottom: y1 - height }).filter(([, px]) => px > 1);
    if (!over.length) return;
    const hit = found.get(what) ?? { what, f0: frame, f1: frame, sides: {} };
    hit.f1 = frame;
    for (const [side, px] of over) hit.sides[side] = Math.max(Math.round(px), hit.sides[side] ?? 0);
    found.set(what, hit);
  };
  const ctx: any = {
    font: "", lineWidth: 1,
    measureText: (s: string) => ({ width: measure(s, size()) }),
    fillRect: (x: number, y: number, w: number, h: number) => box(x, y, x + w, y + h),
    strokeRect: (x: number, y: number, w: number, h: number) => { const l = ctx.lineWidth / 2; box(x - l, y - l, x + w + l, y + h + l); },
    arc: (x: number, y: number, r: number) => { const e = r + ctx.lineWidth / 2; box(x - e, y - e, x + e, y + e); },
    fillText: (s: string, x: number, y: number) => { const w = measure(s, size()) / 2, h = size() / 2; box(x - w, y - h, x + w, y + h); },
    strokeText: (s: string, x: number, y: number) => ctx.fillText(s, x, y),
    save() {}, restore() {}, beginPath() {}, closePath() {}, moveTo() {}, lineTo() {}, stroke() {}, fill() {},
  };
  const size = () => Number(/([\d.]+)px/.exec(ctx.font)?.[1] ?? 10);
  for (frame = 0; frame < frames; frame++) {
    for (const item of items) {
      what = item.name(frame);
      item.draw(ctx, frame);
    }
  }
  return [...found.values()];
};
