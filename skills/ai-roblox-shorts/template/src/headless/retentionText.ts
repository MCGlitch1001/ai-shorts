// Retention format: 1-2 word pop-in captions at 63 % height with the @handle below, and the overlay primitives.
// No imports, so the headless client, the Remotion composition and build-video.ts all share it (and Node can test it).

export type RCaption = { w: string; f: number; a?: number; settled?: boolean }; // a = index of the accented word
export type Overlay = {
  kind: "hud_flash" | "prohibited_badge" | "graphic_diagram" | "day_night_timelapse";
  f0: number;
  frames: number;
  only?: number; // storyboard: draw on this one frame
  text?: string;
  label?: string;
  color?: string;
  x?: number;
  y?: number;
  radius?: number;
  style?: "compare" | "flow";
  items?: { label: string; value?: number }[];
  days?: number;
};

export const CENTER_Y = 0.63;
export const X_HEIGHT = 40; // at 960 px frame height
const EM_PER_XHEIGHT = 1 / 0.548;
const SHORT_WORDS = new Set("a an the to of in on is it at and or my so be as if you i we no".split(" "));
const TWIST = new Set("but except until unless never free wrong instead zero only not".split(" "));
const NUMERIC = /\d|^(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|fifty|hundred|thousand|million|half|double|triple|twice)$/;

/** One word per caption; a short filler word rides with the next one. */
export const retentionCaptions = (words: { w: string; t: number; end: number }[], fps: number, format: (w: string) => string): RCaption[] => {
  const out: RCaption[] = [];
  for (let i = 0; i < words.length; i++) {
    const w = words[i].w, low = w.toLowerCase().replace(/[^a-z]/g, "");
    const next = words[i + 1];
    const join = SHORT_WORDS.has(low) && !/[.?!,]$/.test(w) && next !== undefined && next.t - words[i].end < 0.2 && w.length + next.w.length <= 14;
    const group = join ? [words[i], next] : [words[i]];
    const at = i;
    if (join) i++;
    const shown = group.map((g) => format(g.w)).filter(Boolean);
    if (!shown.length) continue;
    const accent = shown.findIndex((s) => { const k = s.toLowerCase().replace(/[^a-z0-9]/g, ""); return TWIST.has(k) || NUMERIC.test(k); });
    const prev = out.length ? out[out.length - 1].f : -1;
    out.push({ w: shown.join(" "), f: at === 0 ? 0 : Math.max(prev + 1, Math.round((words[at].t - 0.06) * fps)), ...(accent >= 0 ? { a: accent } : {}) });
  }
  return out;
};

export const popScale = (framesSince: number) => (framesSince <= 0 ? 0.72 : framesSince === 1 ? 1.12 : 1);

const text = (ctx: CanvasRenderingContext2D, s: string, x: number, y: number, size: number, fill: string) => {
  ctx.font = `700 ${size}px CaptionFont`;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.lineJoin = "round";
  ctx.lineWidth = Math.max(2, size * 0.16);
  ctx.strokeStyle = "#000000";
  ctx.strokeText(s, x, y);
  ctx.fillStyle = fill;
  ctx.fillText(s, x, y);
};

export const drawRetentionCaption = (ctx: CanvasRenderingContext2D, captions: RCaption[], frame: number, width: number, height: number, handle = "", accent = "#FFDE28") => {
  const k = height / 960, cy = height * CENTER_Y;
  let cap: RCaption | null = null;
  for (const c of captions) if (c.f <= frame) cap = c; else break;
  ctx.save();
  if (cap) {
    let size = X_HEIGHT * EM_PER_XHEIGHT * k * (cap.settled ? 1 : popScale(frame - cap.f));
    ctx.font = `700 ${size}px CaptionFont`;
    const words = cap.w.split(" ");
    const full = ctx.measureText(cap.w).width, limit = width * 0.86;
    if (full > limit) size *= limit / full;
    ctx.font = `700 ${size}px CaptionFont`;
    const space = ctx.measureText(" ").width, widths = words.map((w) => ctx.measureText(w).width);
    let x = width / 2 - (widths.reduce((a, b) => a + b, 0) + space * (words.length - 1)) / 2;
    words.forEach((w, i) => {
      text(ctx, w, x + widths[i] / 2, cy, size, i === cap!.a ? accent : "#FCFCFC");
      x += widths[i] + space;
    });
  }
  if (handle) {
    ctx.globalAlpha = 0.55;
    text(ctx, handle, width / 2, cy + 52 * k, 24 * k, "#FFFFFF");
    ctx.globalAlpha = 1;
  }
  ctx.restore();
};

const pop = (u: number) => (u >= 0.14 ? 1 : u < 0.07 ? 0.75 + (u / 0.07) * 0.35 : 1.1 - ((u - 0.07) / 0.07) * 0.1);

const drawOne = (ctx: CanvasRenderingContext2D, o: Overlay, u: number, length: number, W: number, H: number) => {
  const k = H / 960, color = o.color ?? "#FFDE28";
  if (o.kind === "hud_flash") {
    const flash = Math.max(0, 1 - u / 0.2);
    if (flash > 0) {
      ctx.globalAlpha = 0.85 * flash;
      ctx.strokeStyle = color;
      ctx.lineWidth = 40 * k;
      ctx.strokeRect(20 * k, 20 * k, W - 40 * k, H - 40 * k);
      ctx.globalAlpha = 1;
    }
    const size = 72 * k * pop(u), y = o.y ?? H * 0.3, x = o.x ?? W / 2;
    ctx.font = `700 ${size}px CaptionFont`;
    const w = ctx.measureText(o.text ?? "").width + 48 * k, h = size * 1.5;
    ctx.fillStyle = "rgba(20,20,20,0.85)";
    ctx.fillRect(x - w / 2, y - h / 2, w, h);
    ctx.strokeStyle = color;
    ctx.lineWidth = 6 * k;
    ctx.strokeRect(x - w / 2, y - h / 2, w, h);
    text(ctx, o.text ?? "", x, y, size, color);
  } else if (o.kind === "prohibited_badge") {
    const r = (o.radius ?? 110 * k) * (1.4 - 0.4 * Math.min(1, u / 0.08)), x = o.x ?? W / 2, y = o.y ?? H * 0.36;
    const off = r * Math.cos(Math.PI / 4);
    for (const [c, w] of [["#000000", r / 4.5], ["#E62828", r / 6]] as const) {
      ctx.strokeStyle = c;
      ctx.lineWidth = w;
      ctx.beginPath();
      ctx.arc(x, y, r, 0, Math.PI * 2);
      ctx.moveTo(x - off, y - off);
      ctx.lineTo(x + off, y + off);
      ctx.stroke();
    }
    if (o.label) text(ctx, o.label, x, y + r + 50 * k, 56 * k, "#FF4848");
  } else if (o.kind === "graphic_diagram") {
    const items = o.items ?? [], n = items.length, top = H * 0.14, bot = H * 0.5, left = 40 * k;
    ctx.fillStyle = "rgba(12,12,16,0.86)";
    ctx.fillRect(left, top, W - 2 * left, bot - top);
    ctx.strokeStyle = "#FFFFFF";
    ctx.lineWidth = 5 * k;
    ctx.strokeRect(left, top, W - 2 * left, bot - top);
    let grow = Math.min(1, u / 0.5);
    grow = grow * grow * (3 - 2 * grow);
    if ((o.style ?? "compare") === "compare") {
      const peak = Math.max(...items.map((i) => i.value ?? 0)) || 1, col = (W - 2 * left) / n, base = bot - 70 * k;
      items.forEach((item, i) => {
        const cx = left + col * (i + 0.5), h = (base - top - 80 * k) * ((item.value ?? 0) / peak) * grow;
        ctx.fillStyle = (item.value ?? 0) === peak ? color : "#96969F";
        ctx.fillRect(cx - col * 0.3, base - h, col * 0.6, h);
        text(ctx, String(item.value ?? 0), cx, base - h - 30 * k, 44 * k, "#FFFFFF");
        text(ctx, item.label, cx, bot - 35 * k, 30 * k, "#FFFFFF");
      });
    } else {
      const row = (bot - top - 40 * k) / n;
      items.forEach((item, i) => {
        if (u < i * 0.25) return;
        const cy = top + 20 * k + row * (i + 0.5), half = Math.min(row * 0.32, 44 * k);
        ctx.fillStyle = "#3C3C48";
        ctx.fillRect(W * 0.2, cy - half, W * 0.6, half * 2);
        ctx.strokeStyle = color;
        ctx.lineWidth = 4 * k;
        ctx.strokeRect(W * 0.2, cy - half, W * 0.6, half * 2);
        text(ctx, item.label, W / 2, cy, 36 * k * pop(u - i * 0.25), "#FFFFFF");
        if (i) {
          const y = cy - row / 2;
          ctx.fillStyle = color;
          ctx.beginPath();
          ctx.moveTo(W / 2 - 18 * k, y - 10 * k);
          ctx.lineTo(W / 2 + 18 * k, y - 10 * k);
          ctx.lineTo(W / 2, y + 12 * k);
          ctx.closePath();
          ctx.fill();
        }
      });
    }
  } else if (o.kind === "day_night_timelapse") {
    const days = o.days ?? 1, phase = (u / Math.max(length, 0.05)) * days, cycle = phase % 1;
    const night = Math.max(0, -Math.sin(cycle * Math.PI * 2));
    ctx.fillStyle = `rgba(10,16,60,${(0.47 * night).toFixed(3)})`;
    ctx.fillRect(0, 0, W, H);
    const p = (cycle % 0.5) * 2, x = W * (0.12 + 0.76 * p), y = H * 0.2 - Math.sin(p * Math.PI) * H * 0.1, r = 34 * k;
    ctx.fillStyle = cycle < 0.5 ? "#FFDE3C" : "#DEE4F5";
    ctx.fillRect(x - r, y - r, r * 2, r * 2);
    ctx.strokeStyle = "#000000";
    ctx.lineWidth = 5 * k;
    ctx.strokeRect(x - r, y - r, r * 2, r * 2);
    text(ctx, `day ${Math.min(days, Math.floor(phase) + 1)}`, W / 2, H * 0.3, 52 * k, "#FFFFFF");
  }
};

export const drawOverlays = (ctx: CanvasRenderingContext2D, overlays: Overlay[], frame: number, width: number, height: number, fps = 30) => {
  for (const o of overlays) {
    if (o.only !== undefined ? o.only !== frame : frame < o.f0 || frame >= o.f0 + o.frames) continue;
    ctx.save();
    drawOne(ctx, o, Math.max(0, frame - o.f0) / fps, o.frames / fps, width, height);
    ctx.restore();
  }
};
