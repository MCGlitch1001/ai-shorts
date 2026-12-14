// Blocky captions: up to three words in capitals, hand-made pixel letters with a drop shadow, key words in colour.
// No imports, so build-video.ts, the headless client and the Remotion composition share it (and Node can test it).

export type Caption = { w: string; f: number; c?: string[] }; // c = one colour code per word (none: all white)

export const COLORS: Record<string, string> = { w: "#FFFFFF", y: "#FFDE28", a: "#40E6F0", r: "#FF4848", g: "#5AE65A", p: "#C86EFF", o: "#FFA028" };
export const BASELINE = 682; // bottom of the letters, at 960 px frame height
export const PIXEL = 6; // size of one font pixel at 960 px frame height
const MAX_WORDS = 3, MAX_CHARS = 17;

// 7 rows each, "#" = a filled pixel
const GLYPHS: Record<string, string> = {
  A: ".###./#...#/#...#/#####/#...#/#...#/#...#", B: "####./#...#/#...#/####./#...#/#...#/####.",
  C: ".###./#...#/#..../#..../#..../#...#/.###.", D: "####./#...#/#...#/#...#/#...#/#...#/####.",
  E: "#####/#..../#..../####./#..../#..../#####", F: "#####/#..../#..../####./#..../#..../#....",
  G: ".####/#..../#..../#..##/#...#/#...#/.###.", H: "#...#/#...#/#...#/#####/#...#/#...#/#...#",
  I: "###/.#./.#./.#./.#./.#./###", J: "..###/...#./...#./...#./...#./#..#./.##..",
  K: "#...#/#..#./#.#../##.../#.#../#..#./#...#", L: "#..../#..../#..../#..../#..../#..../#####",
  M: "#...#/##.##/#.#.#/#.#.#/#...#/#...#/#...#", N: "#...#/##..#/##..#/#.#.#/#..##/#..##/#...#",
  O: ".###./#...#/#...#/#...#/#...#/#...#/.###.", P: "####./#...#/#...#/####./#..../#..../#....",
  Q: ".###./#...#/#...#/#...#/#.#.#/#..#./.##.#", R: "####./#...#/#...#/####./#.#../#..#./#...#",
  S: ".####/#..../#..../.###./....#/....#/####.", T: "#####/..#../..#../..#../..#../..#../..#..",
  U: "#...#/#...#/#...#/#...#/#...#/#...#/.###.", V: "#...#/#...#/#...#/#...#/#...#/.#.#./..#..",
  W: "#...#/#...#/#...#/#.#.#/#.#.#/##.##/#...#", X: "#...#/#...#/.#.#./..#../.#.#./#...#/#...#",
  Y: "#...#/#...#/.#.#./..#../..#../..#../..#..", Z: "#####/....#/...#./..#../.#.../#..../#####",
  "0": ".###./#...#/#..##/#.#.#/##..#/#...#/.###.", "1": "..#../.##../..#../..#../..#../..#../.###.",
  "2": ".###./#...#/....#/..##./.#.../#..../#####", "3": "####./....#/....#/.###./....#/....#/####.",
  "4": "...#./..##./.#.#./#..#./#####/...#./...#.", "5": "#####/#..../####./....#/....#/#...#/.###.",
  "6": "..##./.#.../#..../####./#...#/#...#/.###.", "7": "#####/....#/...#./..#../.#.../.#.../.#...",
  "8": ".###./#...#/#...#/.###./#...#/#...#/.###.", "9": ".###./#...#/#...#/.####/....#/...#./.##..",
  "'": "#/#/./././././", "-": ".../.../.../###/.../.../...", ".": "././././././#", ",": "./././././#/#",
  "!": "#/#/#/#/#/./#", "?": ".###./#...#/....#/...#./..#../...../..#..",
};
const rows = (ch: string) => (GLYPHS[ch] ?? GLYPHS["?"]).split("/");

/** Capitals without accents, as the font has them. */
export const shownText = (w: string) => w.normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/’/g, "'").toUpperCase();

const key = (w: string) => w.toLowerCase().replace(/[^a-z0-9]/g, "");

/** Up to three words a caption; a caption also ends at punctuation and before a sound word (breakAfter). */
export const blockCaptions = (words: { shown: string; spoken: string; f: number; breakAfter?: boolean }[], keywords: Record<string, string> = {}): Caption[] => {
  const colours = new Map(Object.entries(keywords).map(([k, v]) => [key(k), v]));
  const out: Caption[] = [];
  let group: typeof words = [];
  const flush = () => {
    if (group.length) out.push({ w: group.map((g) => g.shown).join(" "), f: group[0].f, c: group.map((g) => colours.get(key(g.spoken)) ?? "w") });
    group = [];
  };
  for (const word of words) {
    if (!word.shown) continue;
    if (group.length && [...group, word].map((g) => g.shown).join(" ").length > MAX_CHARS) flush();
    group.push(word);
    if (group.length === MAX_WORDS || word.breakAfter || /[.,:;?!]["')”]*$/.test(word.spoken)) flush();
  }
  flush();
  return out;
};

/** Width of a line of text in font pixels. */
export const blockUnits = (text: string) => shownText(text).split(" ").reduce((sum, w) => sum + [...w].reduce((a, ch) => a + rows(ch)[0].length + 1, 0), 0) + 3 * (text.split(" ").length - 1) - 1;

/** One word at (x, y), in the current fillStyle; returns where the next letter would start. */
const paintWord = (ctx: CanvasRenderingContext2D, word: string, x: number, y: number, px: number) => {
  for (const ch of word) {
    const glyph = rows(ch);
    glyph.forEach((row, j) => {
      for (let col = 0; col < row.length; col++) if (row[col] === "#") ctx.fillRect(x + col * px, y + j * px, px, px);
    });
    x += (glyph[0].length + 1) * px;
  }
  return x;
};

/** A line of blocky text with its drop shadow, top left at (x, y): for labels standing in the 3D world. */
export const paintBlockText = (ctx: CanvasRenderingContext2D, text: string, x: number, y: number, px: number, colour: string) => {
  const words = shownText(text).split(" ");
  for (const shadow of [true, false]) {
    ctx.fillStyle = shadow ? darker(colour) : colour;
    let at = x + (shadow ? px : 0);
    for (const w of words) at = paintWord(ctx, w, at, y + (shadow ? px : 0), px) + 3 * px;
  }
};

const darker = (hex: string) => "#" + [1, 3, 5].map((i) => (parseInt(hex.slice(i, i + 2), 16) >> 2).toString(16).padStart(2, "0")).join("");

export const drawBlockCaption = (ctx: CanvasRenderingContext2D, captions: Caption[], frame: number, width: number, height: number) => {
  let cap: Caption | null = null;
  for (const c of captions) if (c.f <= frame) cap = c; else break;
  if (!cap) return;
  const k = height / 960;
  const words = shownText(cap.w).split(" ");
  const units = words.reduce((sum, w) => sum + [...w].reduce((a, ch) => a + rows(ch)[0].length + 1, 0), 0) + 3 * (words.length - 1);
  let px = Math.max(1, Math.round(PIXEL * k));
  while (units * px > width * 0.9 && px > 2) px--;
  const top = Math.round(BASELINE * k) - 7 * px;
  ctx.save();
  for (const shadow of [true, false]) { // every shadow first, so no letter is shaded by its neighbour
    ctx.shadowColor = shadow ? "rgba(0,0,0,0.75)" : "transparent"; // a soft dark halo keeps it readable on bright sets
    ctx.shadowBlur = shadow ? 6 * k : 0;
    let x = Math.round((width - (units - 1) * px) / 2);
    words.forEach((w, i) => {
      const colour = COLORS[cap!.c?.[i] ?? "w"] ?? COLORS.w;
      ctx.fillStyle = shadow ? darker(colour) : colour;
      const off = shadow ? px : 0;
      x = paintWord(ctx, w, x + off, top + off, px) - off;
      x += 3 * px;
    });
  }
  ctx.restore();
};
