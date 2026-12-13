// Standalone headless browser client for rendering Engine + Captions without Remotion/React.
import { Engine } from "../engine/Engine";
import "../engine/programs";
import { drawBlockCaption, type Caption } from "./blockFont";
import { drawOverlays, type Overlay } from "./overlays";

export type { Caption };


interface InitPayload {
  shots: Record<string, unknown>;
  captions: Caption[];
  width: number;
  height: number;
  scale: number;
  draft: boolean;
  fontUrl: string;
  overlays?: Overlay[]; // retention format
}

let engine: Engine | null = null;
let glCanvas: HTMLCanvasElement | null = null;
let outCanvas: HTMLCanvasElement | null = null;
let outCtx: CanvasRenderingContext2D | null = null;
let captionsList: Caption[] = [];
let frameW = 720;
let frameH = 960;
let fontLoaded = false;
let overlayList: Overlay[] = [];

async function ensureFont(fontUrl: string): Promise<void> {
  if (fontLoaded) return;
  const face = new FontFace("CaptionFont", `url(${fontUrl})`);
  const loaded = await face.load();
  (document.fonts as unknown as { add: (f: FontFace) => void }).add(loaded);
  fontLoaded = true;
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
  overlayList = payload.overlays ?? [];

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
  drawOverlays(outCtx, overlayList, frame, frameW, frameH);
  drawBlockCaption(outCtx, captionsList, frame, frameW, frameH);
  return outCanvas.toDataURL(mime, quality);
};

window.__disposeReel = () => {
  engine?.dispose();
  engine = null;
};
