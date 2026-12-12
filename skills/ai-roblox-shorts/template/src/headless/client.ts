// Standalone headless browser client for rendering Engine + Captions without Remotion/React.
import { Engine } from "../engine/Engine";
import "../engine/programs";
import { drawOverlays, drawRetentionCaption, type Overlay } from "./retentionText";

export type Caption = { w: string; f: number };

const CAPTION_TUNE = { xHeight: 36, baseline: 682, outline: 4, shadow: 2 };
const EM_PER_XHEIGHT = 1 / 0.548;

interface InitPayload {
  shots: Record<string, unknown>;
  captions: Caption[];
  width: number;
  height: number;
  scale: number;
  draft: boolean;
  fontUrl: string;
  style?: string; // "retention": pop-in captions at 63 % and overlays
  handle?: string;
  accent?: string;
  overlays?: Overlay[];
}

let engine: Engine | null = null;
let glCanvas: HTMLCanvasElement | null = null;
let outCanvas: HTMLCanvasElement | null = null;
let outCtx: CanvasRenderingContext2D | null = null;
let captionsList: Caption[] = [];
let frameW = 720;
let frameH = 960;
let fontLoaded = false;
let retention: Pick<InitPayload, "style" | "handle" | "accent" | "overlays"> = {};

async function ensureFont(fontUrl: string): Promise<void> {
  if (fontLoaded) return;
  const face = new FontFace("CaptionFont", `url(${fontUrl})`);
  const loaded = await face.load();
  (document.fonts as unknown as { add: (f: FontFace) => void }).add(loaded);
  fontLoaded = true;
}

function drawCaption(ctx: CanvasRenderingContext2D, frame: number): void {
  let word: string | null = null;
  for (const c of captionsList) {
    if (c.f <= frame) word = c.w;
    else break;
  }
  if (word === null) return;
  const k = frameH / 960;
  const size = CAPTION_TUNE.xHeight * EM_PER_XHEIGHT * k;
  const x = frameW / 2;
  const y = CAPTION_TUNE.baseline * k;
  const s = CAPTION_TUNE.shadow * k;

  ctx.save();
  ctx.font = `700 ${size}px CaptionFont`;
  ctx.textAlign = "center";
  ctx.textBaseline = "alphabetic";
  ctx.lineJoin = "round";
  ctx.miterLimit = 2;
  ctx.lineWidth = CAPTION_TUNE.outline * 2 * k;
  ctx.strokeStyle = "#000000";

  // Hard drop shadow at (+s, +s)
  ctx.fillStyle = "#000000";
  ctx.strokeText(word, x + s, y + s);
  ctx.fillText(word, x + s, y + s);

  // Main white caption with black outline
  ctx.strokeText(word, x, y);
  ctx.fillStyle = "#FCFCFC";
  ctx.fillText(word, x, y);
  ctx.restore();
}

declare global {
  interface Window {
    __initReel: (payload: InitPayload) => Promise<{ renderer: string; webgl2: boolean }>;
    __renderFrame: (frame: number, mime: string, quality: number) => string;
    __disposeReel: () => void;
  }
}

window.__initReel = async (payload: InitPayload) => {
  if (engine) {
    engine.dispose();
    engine = null;
  }
  await ensureFont(payload.fontUrl);
  frameW = payload.width;
  frameH = payload.height;
  captionsList = payload.captions ?? [];
  retention = { style: payload.style, handle: payload.handle, accent: payload.accent, overlays: payload.overlays };

  glCanvas = document.createElement("canvas");
  outCanvas = document.createElement("canvas");
  outCanvas.width = frameW;
  outCanvas.height = frameH;
  outCtx = outCanvas.getContext("2d")!;

  engine = new Engine(glCanvas, frameW, frameH, "reel", payload.shots, payload.scale, { draft: payload.draft });
  return { renderer: engine.info.renderer, webgl2: engine.info.webgl2 };
};

window.__renderFrame = (frame: number, mime = "image/jpeg", quality = 0.95) => {
  if (!engine || !glCanvas || !outCanvas || !outCtx) throw new Error("Engine not initialized");
  const n = engine.samples(frame);
  outCtx.imageSmoothingEnabled = true;
  outCtx.imageSmoothingQuality = "high";
  outCtx.clearRect(0, 0, frameW, frameH);
  for (let j = 0; j < n; j++) {
    engine.renderFrame(n === 1 ? frame : frame - 1 + (j + 1) / n);
    outCtx.globalAlpha = 1 / (j + 1);
    outCtx.drawImage(glCanvas, 0, 0, frameW, frameH);
  }
  outCtx.globalAlpha = 1;
  if (retention.style === "retention") {
    drawOverlays(outCtx, retention.overlays ?? [], frame, frameW, frameH);
    drawRetentionCaption(outCtx, captionsList, frame, frameW, frameH, retention.handle, retention.accent);
  } else drawCaption(outCtx, frame);
  return outCanvas.toDataURL(mime, quality);
};

window.__disposeReel = () => {
  engine?.dispose();
  engine = null;
};
